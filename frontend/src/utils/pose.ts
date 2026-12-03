// 简化骨架：头、肩、肘、腕、髋、膝、踝
export const POSE_CONNECTIONS: Array<[number, number]> = [
  [11, 12],
  [11, 13], [13, 15],
  [12, 14], [14, 16],
  [11, 23], [12, 24], [23, 24],
  [23, 25], [25, 27],
  [24, 26], [26, 28],
]
export const BODY_IDS = new Set<number>([0, ...POSE_CONNECTIONS.flat()])
export const HIGHLIGHT_JOINTS = new Set([13, 14, 25, 26])
export const VIS_THRESHOLD = 0.3

export function drawPose(points: number[][], visibility: number[], canvas: HTMLCanvasElement) {
  const ctx = canvas.getContext('2d')
  if (!ctx) return
  ctx.clearRect(0, 0, canvas.width, canvas.height)
  const w = canvas.width
  const h = canvas.height
  const ok = (i: number) => visibility[i] >= VIS_THRESHOLD && points[i][0] > 0 && points[i][1] > 0
  const xy = (i: number): [number, number] => [points[i][0] * w, points[i][1] * h]

  const segments: Array<[[number, number], [number, number]]> = []
  for (const [a, b] of POSE_CONNECTIONS) {
    if (ok(a) && ok(b)) segments.push([xy(a), xy(b)])
  }
  if (ok(0) && ok(11) && ok(12)) {
    const neck: [number, number] = [
      ((points[11][0] + points[12][0]) / 2) * w,
      ((points[11][1] + points[12][1]) / 2) * h,
    ]
    segments.push([xy(0), neck])
  }

  ctx.save()
  ctx.lineCap = 'round'
  ctx.lineJoin = 'round'
  // 深色描边提升对比，但保持细而干净
  ctx.strokeStyle = 'rgba(8, 20, 30, .45)'
  ctx.lineWidth = Math.max(3, w / 220)
  for (const [p, q] of segments) {
    ctx.beginPath()
    ctx.moveTo(p[0], p[1])
    ctx.lineTo(q[0], q[1])
    ctx.stroke()
  }
  // 实心黄色骨架，去掉光晕避免杂乱
  ctx.strokeStyle = '#FFD400'
  ctx.lineWidth = Math.max(2.5, w / 360)
  for (const [p, q] of segments) {
    ctx.beginPath()
    ctx.moveTo(p[0], p[1])
    ctx.lineTo(q[0], q[1])
    ctx.stroke()
  }
  // 只画头、肩、肘、腕、髋、膝、踝这些主要关节点
  const r = Math.max(2, w / 320)
  BODY_IDS.forEach((i) => {
    if (!ok(i)) return
    const [x, y] = xy(i)
    const radius = i === 0 ? r * 1.8 : HIGHLIGHT_JOINTS.has(i) ? r * 1.25 : r
    ctx.beginPath()
    ctx.arc(x, y, radius, 0, Math.PI * 2)
    ctx.fillStyle = '#FFFFFF'
    ctx.fill()
    ctx.strokeStyle = '#FFD400'
    ctx.lineWidth = Math.max(1, w / 700)
    ctx.stroke()
  })
  ctx.restore()
}

export function computeAngle(
  points: number[][], visibility: number[], a: number, b: number, c: number,
  w: number, h: number,
): number | null {
  const visible = (i: number) => visibility[i] >= VIS_THRESHOLD && points[i][0] > 0 && points[i][1] > 0
  if (!visible(a) || !visible(b) || !visible(c)) return null
  const ax = points[a][0] * w
  const ay = points[a][1] * h
  const bx = points[b][0] * w
  const by = points[b][1] * h
  const cx = points[c][0] * w
  const cy = points[c][1] * h
  const v1 = [ax - bx, ay - by]
  const v2 = [cx - bx, cy - by]
  const m1 = Math.hypot(v1[0], v1[1])
  const m2 = Math.hypot(v2[0], v2[1])
  if (!m1 || !m2) return null
  const cos = Math.max(-1, Math.min(1, (v1[0] * v2[0] + v1[1] * v2[1]) / (m1 * m2)))
  return (Math.acos(cos) * 180) / Math.PI
}

export function frameIndexAt(times: number[], t: number): number {
  if (!times.length) return -1
  if (t <= times[0]) return 0
  if (t >= times[times.length - 1]) return times.length - 1
  let lo = 0
  let hi = times.length - 1
  while (lo + 1 < hi) {
    const mid = (lo + hi) >> 1
    if (times[mid] <= t) lo = mid
    else hi = mid
  }
  return t - times[lo] <= times[hi] - t ? lo : hi
}
