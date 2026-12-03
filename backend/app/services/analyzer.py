"""分析引擎服务：桥接 swimcoach 计算层 ↔ DB AnalysisRun。"""

from __future__ import annotations

import asyncio
import time
import traceback
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from swimcoach.pose.extractor import PoseExtractor
from swimcoach.analysis.metrics import frame_series, summarize
from swimcoach.analysis.diagnosis import evaluate
from app.core.config import get_settings
from app.db.models import AnalysisRun, AnalysisStatusEnum, StrokeEnum
from app.db.session import get_factory


def _compute(video_path: str, stroke: str, sex: str, lm_path: Path) -> tuple[dict, dict]:
    """在线程中执行耗时计算，避免阻塞 FastAPI 事件循环。"""
    with PoseExtractor() as pe:
        seq = pe.extract(video_path, sample_fps=15.0, progress=None)
    series = frame_series(seq)
    metrics = summarize(seq, series)
    diag = evaluate(metrics, sex=sex, stroke=stroke)
    seq.save(lm_path)
    return metrics, diag


async def run_analysis(run_id: str) -> None:
    """使用独立 DB session 执行后台分析，并可靠持久化终态。"""
    factory = get_factory()
    t0 = time.time()
    try:
        async with factory() as db:
            result = await db.execute(
                select(AnalysisRun)
                .options(selectinload(AnalysisRun.video))
                .where(AnalysisRun.id == run_id)
            )
            run = result.scalar_one_or_none()
            if run is None:
                return

            run.status = AnalysisStatusEnum.RUNNING
            run.error = None
            await db.commit()

            video_path = run.video.file_path
            stroke = run.stroke.value.lower() if isinstance(run.stroke, StrokeEnum) else run.stroke
            sex = run.sex

            s = get_settings()
            lm_dir = s.landmarks_path / run.id
            lm_dir.mkdir(parents=True, exist_ok=True)
            lm_path = lm_dir / "landmarks.npz"

            metrics, diag = await asyncio.to_thread(
                _compute, video_path, stroke, sex, lm_path
            )

            run.landmarks_path = str(lm_path)
            run.metrics_json = metrics
            run.findings_json = diag["findings"]
            run.targets_json = diag["targets"]
            run.score = diag["score"]
            run.summary = diag["summary"]
            run.duration_sec = round(time.time() - t0, 2)
            run.status = AnalysisStatusEnum.DONE
            await db.commit()
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}"
        async with factory() as db:
            run = await db.get(AnalysisRun, run_id)
            if run is not None:
                run.status = AnalysisStatusEnum.FAILED
                run.error = error
                run.duration_sec = round(time.time() - t0, 2)
                await db.commit()
