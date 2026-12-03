"""启动种子：默认账号与标准课程模板，均可重复执行。"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.models import (
    RoleEnum,
    StrokeEnum,
    Template,
    TemplateVisibilityEnum,
    User,
)
from app.db.session import get_factory
from app.services.presets import ensure_user_presets


BREASTSTROKE_10 = {
    "audience": "零基础或仅具基础水性、以掌握蛙泳为目标的儿童或成人学员",
    "total_lessons": 10,
    "final_goal": "在安全保障下独立连续蛙泳 25 米，手腿换气节奏基本完整；未达标者获得针对性复习建议",
    "lessons": [
        {
            "order": 1,
            "title": "水中适应与憋气",
            "objective": "消除怕水，建立安全意识，敢于面部入水并掌握基础呼吸",
            "content": "健康问询与泳池安全规则、岸上热身、水中行走、扶边低头憋气和水中呼气。",
            "drills": ["扶边憋气从 3 秒逐步到 10 秒，完成 5 组", "水中行走配合低头呼气 2 组", "水中寻宝或泼水适应游戏"],
            "pass_standard": "在教练保护下主动将面部入水，能扶边憋气 10 秒并完成连续水中呼气，无明显挣扎。",
        },
        {
            "order": 2,
            "title": "漂浮与蹬壁滑行",
            "objective": "掌握俯卧漂浮、安全站立和蹬壁流线滑行",
            "content": "复习呼吸，练习俯卧漂浮、漂浮后收腿站立、蹬壁时双臂前伸和身体流线。",
            "drills": ["教练托腹辅助漂浮后逐步放手", "俯卧漂浮 5 秒并独立站起，完成 5 次", "蹬壁流线滑行 3 米，完成 6 次"],
            "pass_standard": "能独立俯卧漂浮 5 秒并安全站起，蹬壁后保持流线滑行约 3 米。",
        },
        {
            "order": 3,
            "title": "蛙泳腿分解",
            "objective": "理解并初步掌握收、翻、蹬、夹的完整动作链",
            "content": "岸上模仿收腿、翻脚、向外向后蹬夹，再进行扶边和扶板水中练习。",
            "drills": ["岸上慢速分解模仿 20 次", "扶边蛙泳腿 2 组", "扶板蛙泳腿 10 米，完成 4 组"],
            "pass_standard": "扶板连续蹬腿 10 米，能主动翻脚，左右动作基本对称，蹬夹后有短暂滑行。",
        },
        {
            "order": 4,
            "title": "蛙泳腿配合滑行",
            "objective": "建立一次蹬夹一次滑行的节奏，减少抢腿和多余动作",
            "content": "从扶板过渡到徒手蹬腿，强调蹬夹结束后的身体伸展与短暂滑行。",
            "drills": ["扶板一蹬一滑 10 米，完成 3 组", "徒手一蹬一滑 10 米，完成 4 组", "蹬腿比远并记录每次动作次数"],
            "pass_standard": "徒手连续蹬腿 10 米，每次蹬夹后滑行 1—2 秒，身体不明显下沉。",
        },
        {
            "order": 5,
            "title": "蛙泳手臂动作",
            "objective": "掌握外划、抱水、内收和前伸，避免过宽或过深划水",
            "content": "岸上划臂模仿、浅水站立划水、夹板划臂，强调外划不超过肩宽和前伸充分。",
            "drills": ["岸上划臂模仿 20 次", "浅水站立划水与呼吸分解 2 组", "夹板划臂 10 米，完成 4 组"],
            "pass_standard": "夹板划臂 10 米，外划不过肩、双手内收后充分前伸，躯干基本稳定。",
        },
        {
            "order": 6,
            "title": "完整配合（无换气）",
            "objective": "建立划手、前伸、蹬夹、滑行的手腿先后关系",
            "content": "在憋气状态下完成一次划手配合一次蹬腿，重点纠正手腿同时发力。",
            "drills": ["原地口令分解配合 20 次", "短距离憋气配合游 5 米，完成 6 组", "每次配合后保持滑行 2 秒"],
            "pass_standard": "连续完成 5 组手腿配合，顺序清楚，一次划手对应一次蹬腿，并有明显滑行。",
        },
        {
            "order": 7,
            "title": "蛙泳换气",
            "objective": "将划手、抬头吸气、低头呼气加入完整配合",
            "content": "练习划手时自然抬头吸气、双手前伸时低头入水，避免猛抬头和长时间停顿。",
            "drills": ["岸上划手换气模仿 20 次", "扶边划手换气 2 组", "短距离完整配合换气 5 米，完成 6 组"],
            "pass_standard": "连续完成 5 次划手换气，吸气后能主动低头，节奏不因换气明显中断。",
        },
        {
            "order": 8,
            "title": "换气强化与节奏",
            "objective": "稳定划手吸气、前伸呼气、蹬夹滑行的完整节奏",
            "content": "从短距离分解过渡到连续游进，保持每次动作一次换气，减少无效抬头和抢节奏。",
            "drills": ["完整配合连续游 10 米，完成 3 组", "完整配合连续游 15 米，完成 2 组", "口令节奏练习：划手吸气—低头前伸—蹬夹—滑行"],
            "pass_standard": "连续蛙泳 15 米，换气与手腿配合基本同步，游进方向稳定，无需中途扶边。",
        },
        {
            "order": 9,
            "title": "完整蛙泳 25 米",
            "objective": "在完整配合基础上提高连续游进能力并定位个人主要问题",
            "content": "进行 15 米复习和 25 米完整练习，教练记录换气、腿部对称、身体位置和节奏问题。",
            "drills": ["完整配合 15 米，完成 2 组", "25 米连续游进练习", "针对个人主要问题做 2 组分解纠错"],
            "pass_standard": "能在保护下连续蛙泳 15—25 米，游进方向稳定，换气节奏不紊乱，并明确一项待改进问题。",
        },
        {
            "order": 10,
            "title": "巩固与考核",
            "objective": "完成 25 米结课考核，形成后续训练建议",
            "content": "复习安全与关键技术，进行 25 米完整蛙泳考核，记录完成情况及主要技术表现。",
            "drills": ["考前热身与关键技术复习", "25 米完整蛙泳考核", "结课反馈并制定个人复习清单"],
            "pass_standard": "独立连续蛙泳 25 米，手腿换气节奏基本完整；若未达标，明确复训内容和下一次考核目标。",
        },
    ],
}


async def _ensure_user(
    db: AsyncSession, username: str, password: str, name: str, role: RoleEnum
) -> User:
    user = (
        await db.execute(select(User).where(User.username == username))
    ).scalar_one_or_none()
    if user is not None:
        return user
    user = User(
        username=username,
        password_hash=hash_password(password),
        name=name,
        role=role,
    )
    db.add(user)
    await db.flush()
    return user


async def run() -> None:
    s = get_settings()
    factory = get_factory()
    async with factory() as db:
        await _ensure_user(
            db, s.bootstrap_admin, s.bootstrap_admin_pw, "系统管理员", RoleEnum.SYSTEM_ADMIN
        )
        head = await _ensure_user(
            db, s.bootstrap_head_coach, s.bootstrap_head_coach_pw, "教练负责人", RoleEnum.HEAD_COACH
        )
        if head.name == "总教练":
            head.name = "教练负责人"
        coach = await _ensure_user(
            db, s.bootstrap_coach, s.bootstrap_coach_pw, "示范教练", RoleEnum.COACH
        )
        if coach.manager_id is None:
            coach.manager_id = head.id
        await ensure_user_presets(db, head)
        await ensure_user_presets(db, coach)

        template_name = "零基础蛙泳10课"
        template = (
            await db.execute(
                select(Template).where(
                    Template.name == template_name,
                    Template.author_id == head.id,
                )
            )
        ).scalar_one_or_none()
        if template is None:
            db.add(
                Template(
                    author_id=head.id,
                    name=template_name,
                    stroke=StrokeEnum.BREASTSTROKE,
                    sex="male",
                    visibility=TemplateVisibilityEnum.PUBLIC,
                    description="按水性、腿部、手臂、呼吸、配合和考核渐进编排；实际进度应根据学员水性与安全情况调整。",
                    course_json=BREASTSTROKE_10,
                )
            )
        elif template.course_json is None:
            template.course_json = BREASTSTROKE_10

        await db.commit()
        print("[seed] 默认账号与零基础蛙泳10课已就绪")


if __name__ == "__main__":
    asyncio.run(run())
