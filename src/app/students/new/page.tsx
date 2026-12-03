import { createStudent } from "@/server/students";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Field, Input, Select, Textarea } from "@/components/ui/input";

export default function NewStudentPage() {
  return (
    <div className="max-w-2xl space-y-6">
      <h1 className="text-xl font-bold text-slate-900">新建学员</h1>
      <Card>
        <CardHeader>
          <CardTitle>基础信息</CardTitle>
        </CardHeader>
        <CardContent>
          <form action={createStudent} className="space-y-4">
            <div className="grid grid-cols-2 gap-4">
              <Field label="姓名 *">
                <Input name="name" required placeholder="学员姓名" />
              </Field>
              <Field label="性别">
                <Select name="gender" defaultValue="">
                  <option value="">未填写</option>
                  <option value="MALE">男</option>
                  <option value="FEMALE">女</option>
                  <option value="OTHER">其他</option>
                </Select>
              </Field>
              <Field label="出生日期">
                <Input name="birthDate" type="date" />
              </Field>
              <Field label="联系电话">
                <Input name="phone" placeholder="学员本人电话（可选）" />
              </Field>
              <Field label="身高(cm)">
                <Input name="height" type="number" step="0.1" />
              </Field>
              <Field label="体重(kg)">
                <Input name="weight" type="number" step="0.1" />
              </Field>
            </div>
            <div className="border-t pt-4">
              <h3 className="mb-3 text-sm font-medium text-slate-700">家长信息</h3>
              <div className="grid grid-cols-3 gap-4">
                <Field label="家长姓名">
                  <Input name="guardianName" placeholder="如：张先生" />
                </Field>
                <Field label="家长电话">
                  <Input name="guardianPhone" placeholder="微信/手机" />
                </Field>
                <Field label="关系">
                  <Select name="guardianRelation" defaultValue="">
                    <option value="">未填写</option>
                    <option value="父">父</option>
                    <option value="母">母</option>
                    <option value="爷爷">爷爷</option>
                    <option value="奶奶">奶奶</option>
                    <option value="其他">其他</option>
                  </Select>
                </Field>
              </div>
            </div>
            <Field label="备注">
              <Textarea name="note" placeholder="如：怕水、有哮喘、之前学过蛙泳等" />
            </Field>
            <div className="flex justify-end gap-2 pt-2">
              <Button type="submit">保存学员</Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
