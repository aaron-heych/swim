import { PrismaClient } from "@prisma/client";
import bcrypt from "bcryptjs";

const prisma = new PrismaClient();

// 标准课程模板数据：蛙泳10天包 / 怕水适应5天 / 自由泳12天
type Seg = { type: string; name: string; content?: string; durationMin?: number; isCore?: boolean };

const breaststroke10: { title: string; objective: string; segments: Seg[] }[] = [
  { title: "水中适应与憋气", objective: "消除怕水，学会憋气入水", segments: [
    { type: "SAFETY", name: "课前安全检查", content: "水质水温、救生器材、学员健康问询", isCore: true },
    { type: "WARMUP", name: "岸上热身操", durationMin: 10 },
    { type: "MAIN", name: "水中行走与憋气", content: "扶边憋气3-5秒，逐步到10秒", durationMin: 20, isCore: true },
    { type: "GAME", name: "水中寻宝游戏", durationMin: 10 },
    { type: "RELAX", name: "放松漂浮", durationMin: 5 },
  ]},
  { title: "漂浮与蹬壁滑行", objective: "学会俯卧漂浮与蹬壁滑行", segments: [
    { type: "SAFETY", name: "课前安全检查", isCore: true },
    { type: "WARMUP", name: "复习憋气", durationMin: 10 },
    { type: "MAIN", name: "俯卧漂浮", content: "教练托腹，逐步放手", durationMin: 20, isCore: true },
    { type: "MAIN", name: "蹬壁滑行", durationMin: 10 },
    { type: "RELAX", name: "仰漂放松", durationMin: 5 },
  ]},
  { title: "蛙泳腿分解", objective: "掌握蛙泳腿收翻蹬夹", segments: [
    { type: "SAFETY", name: "课前安全检查", isCore: true },
    { type: "WARMUP", name: "复习漂浮滑行", durationMin: 10 },
    { type: "KICK", name: "岸上蛙泳腿模仿", durationMin: 10 },
    { type: "KICK", name: "扶板蛙泳腿", content: "收翻蹬夹，强调翻脚掌", durationMin: 20, isCore: true },
    { type: "RELAX", name: "放松", durationMin: 5 },
  ]},
  { title: "蛙泳腿配合滑行", objective: "腿与滑行节奏配合", segments: [
    { type: "SAFETY", name: "课前安全检查", isCore: true },
    { type: "WARMUP", name: "复习扶板蛙泳腿", durationMin: 10 },
    { type: "KICK", name: "无板蛙泳腿滑行", durationMin: 20, isCore: true },
    { type: "GAME", name: "蹬腿比远", durationMin: 10 },
  ]},
  { title: "蛙泳手臂动作", objective: "学会蛙泳划臂", segments: [
    { type: "SAFETY", name: "课前安全检查", isCore: true },
    { type: "WARMUP", name: "复习蛙泳腿", durationMin: 10 },
    { type: "ARM", name: "岸上划臂模仿", durationMin: 10 },
    { type: "ARM", name: "夹板划臂", content: "高肘划水，内收前伸", durationMin: 20, isCore: true },
  ]},
  { title: "完整配合（无换气）", objective: "手腿配合不换气", segments: [
    { type: "SAFETY", name: "课前安全检查", isCore: true },
    { type: "WARMUP", name: "复习手腿分解", durationMin: 10 },
    { type: "MAIN", name: "完整配合憋气游", content: "1次手1次腿，滑行2秒", durationMin: 25, isCore: true },
  ]},
  { title: "蛙泳换气", objective: "手换气配合", segments: [
    { type: "SAFETY", name: "课前安全检查", isCore: true },
    { type: "WARMUP", name: "复习完整配合", durationMin: 10 },
    { type: "BREATHING", name: "岸上换气模仿", durationMin: 10 },
    { type: "BREATHING", name: "水中换气配合", content: "划手抬头吸气，前伸低头呼气", durationMin: 20, isCore: true },
  ]},
  { title: "换气强化与节奏", objective: "稳定换气节奏", segments: [
    { type: "SAFETY", name: "课前安全检查", isCore: true },
    { type: "BREATHING", name: "换气连续游15米", durationMin: 25, isCore: true },
    { type: "GAME", name: "换气次数比少", durationMin: 10 },
  ]},
  { title: "完整蛙泳25米", objective: "能独立游25米", segments: [
    { type: "SAFETY", name: "课前安全检查", isCore: true },
    { type: "MAIN", name: "完整蛙泳25米", durationMin: 25, isCore: true },
    { type: "DRILL", name: "蹬腿长滑行练习", durationMin: 10 },
  ]},
  { title: "巩固与考核", objective: "独立蛙泳25米达标", segments: [
    { type: "SAFETY", name: "课前安全检查", isCore: true },
    { type: "MAIN", name: "25米考核", content: "计时、动作评分", durationMin: 20, isCore: true },
    { type: "SUMMARY", name: "结课总结与下阶段建议", durationMin: 10 },
  ]},
];

const waterAdapt5: { title: string; objective: string; segments: Seg[] }[] = [
  { title: "认识水与戏水", objective: "消除恐惧", segments: [
    { type: "SAFETY", name: "课前安全检查", isCore: true },
    { type: "WARMUP", name: "岸上热身", durationMin: 10 },
    { type: "GAME", name: "泼水游戏", durationMin: 20 },
    { type: "RELAX", name: "坐池边泡脚", durationMin: 5 },
  ]},
  { title: "憋气入水", objective: "脸入水憋气", segments: [
    { type: "SAFETY", name: "课前安全检查", isCore: true },
    { type: "MAIN", name: "憋气低头", durationMin: 20, isCore: true },
    { type: "GAME", name: "水下睁眼数指", durationMin: 10 },
  ]},
  { title: "水中漂浮", objective: "俯仰漂浮", segments: [
    { type: "SAFETY", name: "课前安全检查", isCore: true },
    { type: "MAIN", name: "俯漂与仰漂", durationMin: 25, isCore: true },
  ]},
  { title: "蹬壁滑行", objective: "借助蹬壁滑行", segments: [
    { type: "SAFETY", name: "课前安全检查", isCore: true },
    { type: "MAIN", name: "蹬壁滑行", durationMin: 25, isCore: true },
  ]},
  { title: "综合复习", objective: "巩固适应性", segments: [
    { type: "SAFETY", name: "课前安全检查", isCore: true },
    { type: "MAIN", name: "漂浮滑行综合", durationMin: 25 },
    { type: "SUMMARY", name: "评估是否进入泳姿学习", durationMin: 10 },
  ]},
];

async function createTemplate(
  authorId: string,
  name: string,
  stroke: any,
  level: number,
  goal: string,
  lessons: { title: string; objective: string; segments: Seg[] }[]
) {
  const t = await prisma.courseTemplate.create({
    data: {
      name, stroke, level, totalLessons: lessons.length, goal,
      visibility: "PUBLIC", isStandard: true, authorId,
      lessons: {
        create: lessons.map((l, i) => ({
          order: i + 1, title: l.title, objective: l.objective,
          segments: {
            create: l.segments.map((s, j) => ({
              type: s.type as any, name: s.name, content: s.content, durationMin: s.durationMin,
              isCore: !!s.isCore, order: j,
            })),
          },
        })),
      },
    },
  });
  return t;
}

async function main() {
  console.log("🌱 开始种子数据...");

  // 创建教练账号
  const pw = await bcrypt.hash("123456", 10);
  const admin = await prisma.user.upsert({
    where: { phone: "13800000001" },
    update: {},
    create: { phone: "13800000001", passwordHash: pw, name: "王教练", role: "HEAD_COACH" },
  });
  const coach = await prisma.user.upsert({
    where: { phone: "13800000002" },
    update: {},
    create: { phone: "13800000002", passwordHash: pw, name: "李教练", role: "COACH" },
  });
  console.log(`  ✓ 教练账号：王教练/李教练（密码均为 123456）`);

  // 场馆与泳道
  const venue = await prisma.venue.upsert({
    where: { id: "venue-1" },
    update: {},
    create: { id: "venue-1", name: "阳光游泳馆", address: "示例路1号" },
  });
  await prisma.lane.upsert({ where: { id: "lane-1" }, update: {}, create: { id: "lane-1", venueId: venue.id, name: "1号泳道", length: 25 } });
  await prisma.lane.upsert({ where: { id: "lane-2" }, update: {}, create: { id: "lane-2", venueId: venue.id, name: "2号泳道", length: 25 } });

  // 标准模板
  await createTemplate(admin.id, "零基础蛙泳10天包", "BREASTSTROKE", 3, "能独立蛙泳25米，换气顺畅", breaststroke10);
  await createTemplate(admin.id, "怕水适应5天包", "WATER_ADAPT", 1, "消除怕水，能漂浮滑行", waterAdapt5);
  console.log("  ✓ 标准课程模板：蛙泳10天包、怕水适应5天包");

  // 示例学员
  const s1 = await prisma.student.upsert({
    where: { id: "student-1" },
    update: {},
    create: {
      id: "student-1", name: "小明", gender: "MALE", birthDate: new Date("2016-05-01"),
      guardianName: "张女士", guardianPhone: "13900000001", guardianRelation: "母",
      height: 120, weight: 25, note: "怕水，需要多鼓励",
    },
  });
  const s2 = await prisma.student.upsert({
    where: { id: "student-2" },
    update: {},
    create: {
      id: "student-2", name: "小红", gender: "FEMALE", birthDate: new Date("2015-08-15"),
      guardianName: "李先生", guardianPhone: "13900000002", guardianRelation: "父",
      height: 130, weight: 28,
    },
  });
  console.log("  ✓ 示例学员：小明、小红");

  // 教具库存
  for (const [name, total] of [["浮板", 20], ["背漂", 15], ["浮条", 30], ["救生圈", 5]] as const) {
    await prisma.equipment.upsert({
      where: { id: `eq-${name}` },
      update: {},
      create: { id: `eq-${name}`, venueId: venue.id, name, total, available: total },
    });
  }
  console.log("  ✓ 教具库存");

  console.log("🌱 种子完成！");
}

main()
  .catch((e) => { console.error(e); process.exit(1); })
  .finally(() => prisma.$disconnect());
