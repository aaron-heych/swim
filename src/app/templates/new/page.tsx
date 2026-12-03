import { createTemplate } from "@/server/templates";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Field, Input, Select, Textarea } from "@/components/ui/input";

export default function NewTemplatePage() {
  return (
    <div className="max-w-2xl space-y-6">
      <h1 className="text-xl font-bold text-slate-900">新建课程模板</h1>
      <Card>
        <CardContent className="p-6">
          <form action={createTemplate} className="space-y-4">
            <Field label="模板名称 *">
              <Input name="name" required placeholder="如：零基础蛙泳10天包" />
            </Field>
            <div className="grid grid-cols-3 gap-4">
              <Field label="泳姿 *">
                <Select name="stroke" defaultValue="BREASTSTROKE">
                  <option value="WATER_ADAPT">怕水适应</option>
                  <option value="BREASTSTROKE">蛙泳</option>
                  <option value="FREESTYLE">自由泳</option>
                  <option value="BACKSTROKE">仰泳</option>
                  <option value="BUTTERFLY">蝶泳</option>
                  <option value="MIXED">四式精进</option>
                </Select>
              </Field>
              <Field label="分级 1-10" hint="参考香港泳天十级">
                <Input name="level" type="number" min={1} max={10} defaultValue={1} required />
              </Field>
              <Field label="总课时数">
                <Input name="totalLessons" type="number" defaultValue={10} required />
              </Field>
            </div>
            <Field label="完成目标 *">
              <Textarea name="goal" required placeholder="如：能独立蛙泳25米，换气顺畅" />
            </Field>
            <Field label="说明">
              <Textarea name="description" placeholder="适用人群、前置要求等" />
            </Field>
            <div className="flex justify-end">
              <Button type="submit">创建模板</Button>
            </div>
            <p className="text-xs text-slate-400">创建后可在模板详情页为每节课添加"乐高式"环节（热身/主项/游戏/放松/安全节点等）。</p>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
