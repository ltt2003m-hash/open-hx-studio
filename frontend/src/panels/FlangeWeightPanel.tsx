import React from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  Scale,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import {
  FLANGE_RECORDS,
  SHOP_5ALLOY_KEYS,
  chordToPcdMm,
  generateFlangeDxf,
  generateFlangeStep,
  generateFlangeStl,
  renderFlangeCollisionSvg,
} from '@/lib/kernel'
import { downloadTextFile } from '@/lib/download'

interface FlangeWeightPanelProps {
  lang: 'en' | 'zh'
  flangeInputs: { dn: number; od: number; pcd: number; chord: number; bolts: number; hole: number; compareIdx: number }
  setFlangeInputs: React.Dispatch<React.SetStateAction<any>>
  flangeMatches: any[]
  collision: any
  quoteB: { rows: number; wall: number; mat: string; finPitch: number }
  setQuoteB: React.Dispatch<React.SetStateAction<any>>
  audit: any
  corrInputs: { h2o: number; so3: number; hcl: number; wallTemp: number; chloride: number; designPress: number; equipType: string }
  setCorrInputs: React.Dispatch<React.SetStateAction<any>>
  corrRes: any
  scopeRes: any
}

export function FlangeWeightPanel({
  lang,
  flangeInputs,
  setFlangeInputs,
  flangeMatches,
  collision,
  quoteB,
  setQuoteB,
  audit,
  corrInputs,
  setCorrInputs,
  corrRes,
  scopeRes,
}: FlangeWeightPanelProps) {
  const zh = lang === 'zh'
  const topFlange = flangeMatches?.[0]
  const compareRec = FLANGE_RECORDS[flangeInputs.compareIdx] || FLANGE_RECORDS[0]
  const collisionSvg = topFlange && compareRec ? renderFlangeCollisionSvg(topFlange, compareRec) : ''

  const massChartData = audit
    ? [
        {
          name: zh ? '报价 A (当前基准)' : 'Quote A (Baseline)',
          [zh ? '基管重 (kg)' : 'Tubes (kg)']: Number(audit.quote_a?.tube_mass_kg ?? 0),
          [zh ? '翅片重 (kg)' : 'Fins (kg)']: Number(audit.quote_a?.fin_mass_kg ?? 0),
          [zh ? '总净重 (kg)' : 'Total (kg)']: Number(audit.quote_a?.bare_core_mass_kg ?? 0),
        },
        {
          name: zh ? '报价 B (竞品对比)' : 'Quote B (Vendor)',
          [zh ? '基管重 (kg)' : 'Tubes (kg)']: Number(audit.quote_b?.tube_mass_kg ?? 0),
          [zh ? '翅片重 (kg)' : 'Fins (kg)']: Number(audit.quote_b?.fin_mass_kg ?? 0),
          [zh ? '总净重 (kg)' : 'Total (kg)']: Number(audit.quote_b?.bare_core_mass_kg ?? 0),
        },
      ]
    : []

  return (
    <div className="space-y-6">
      {/* 5-Standard Flange Caliper Matcher & Collision Visualizer */}
      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2 pb-4">
          <div>
            <CardTitle className="text-lg">
              {zh ? '五国法兰卡尺反查与螺栓孔防撞检测' : '5-Standard Flange Caliper Matcher & Bolt-Hole Collision Guard'}
            </CardTitle>
            <CardDescription>
              {zh
                ? '覆盖 DN15–DN600（HG/T 20592 · EN 1092-1 · ANSI/ASME B16.5 · JIS B2220 · GOST 33259），实时识别 DN65 8孔陷阱与 GOST/EN 外径 5mm 差值。'
                : 'Covers DN15–DN600 across HG/T 20592, EN 1092-1, ASME B16.5, JIS B2220 & GOST 33259 with live PCD/OD clash detection.'}
            </CardDescription>
          </div>
          {topFlange && (
            <div className="flex flex-wrap gap-2">
              <Button
                size="sm"
                onClick={() => downloadTextFile(`flange_${topFlange.standard}_DN${topFlange.dn_mm}.step`, generateFlangeStep(topFlange), 'application/step', lang)}
              >
                <Download className="mr-1.5 h-3.5 w-3.5" />
                .STEP
              </Button>
              <Button
                size="sm"
                variant="outline"
                onClick={() => downloadTextFile(`flange_${topFlange.standard}_DN${topFlange.dn_mm}.dxf`, generateFlangeDxf(topFlange), 'application/dxf', lang)}
              >
                <Download className="mr-1.5 h-3.5 w-3.5" />
                R12 .DXF
              </Button>
              <Button
                size="sm"
                variant="outline"
                onClick={() => downloadTextFile(`flange_${topFlange.standard}_DN${topFlange.dn_mm}.stl`, generateFlangeStl(topFlange), 'model/stl', lang)}
              >
                <Download className="mr-1.5 h-3.5 w-3.5" />
                .STL
              </Button>
            </div>
          )}
        </CardHeader>
        <CardContent className="grid gap-6 lg:grid-cols-12">
          <div className="space-y-4 lg:col-span-5">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label className="text-xs">DN (mm)</Label>
                <Input
                  type="number"
                  value={flangeInputs.dn}
                  onChange={(e) => setFlangeInputs((p: any) => ({ ...p, dn: Number(e.target.value) }))}
                />
              </div>
              <div>
                <Label className="text-xs">{zh ? '外径 OD (mm)' : 'Flange OD (mm)'}</Label>
                <Input
                  type="number"
                  value={flangeInputs.od}
                  onChange={(e) => setFlangeInputs((p: any) => ({ ...p, od: Number(e.target.value) }))}
                />
              </div>
              <div>
                <Label className="text-xs">{zh ? '螺栓节圆 PCD (mm)' : 'Bolt Circle PCD (mm)'}</Label>
                <Input
                  type="number"
                  value={flangeInputs.pcd}
                  onChange={(e) => setFlangeInputs((p: any) => ({ ...p, pcd: Number(e.target.value) }))}
                />
              </div>
              <div>
                <Label className="text-xs">{zh ? '螺栓孔数' : 'Bolt Count'}</Label>
                <Input
                  type="number"
                  value={flangeInputs.bolts}
                  onChange={(e) => setFlangeInputs((p: any) => ({ ...p, bolts: Number(e.target.value) }))}
                />
              </div>
              <div>
                <Label className="text-xs">{zh ? '孔径 Hole (mm)' : 'Bolt Hole (mm)'}</Label>
                <Input
                  type="number"
                  value={flangeInputs.hole}
                  onChange={(e) => setFlangeInputs((p: any) => ({ ...p, hole: Number(e.target.value) }))}
                />
              </div>
              <div>
                <Label className="text-xs">{zh ? '相邻孔弦长反算 PCD (mm)' : 'Adj. Hole Chord → PCD'}</Label>
                <div className="flex gap-1">
                  <Input
                    type="number"
                    step="0.1"
                    value={flangeInputs.chord}
                    onChange={(e) => setFlangeInputs((p: any) => ({ ...p, chord: Number(e.target.value) }))}
                  />
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    className="shrink-0 px-2 text-[11px]"
                    onClick={() => {
                      try {
                        const calcPcd = chordToPcdMm(Number(flangeInputs.chord), Number(flangeInputs.bolts))
                        setFlangeInputs((p: any) => ({ ...p, pcd: calcPcd }))
                      } catch {
                        /* ignore invalid chord */
                      }
                    }}
                  >
                    {zh ? '反算' : 'Calc'}
                  </Button>
                </div>
              </div>
              <div className="col-span-2 sm:col-span-3">
                <Label className="text-xs">{zh ? '对比目标法兰' : 'Compare Against'}</Label>
                <select
                  value={flangeInputs.compareIdx}
                  onChange={(e) => setFlangeInputs((p: any) => ({ ...p, compareIdx: Number(e.target.value) }))}
                  className="flex h-9 w-full rounded-md border border-input bg-background px-2.5 text-xs text-foreground"
                >
                  {FLANGE_RECORDS.filter((r: any) => r.dn_mm === Number(flangeInputs.dn) || FLANGE_RECORDS.indexOf(r) < 25).map(
                    (r: any) => {
                      const idx = FLANGE_RECORDS.indexOf(r)
                      return (
                        <option key={idx} value={idx}>
                          {r.standard} DN{r.dn_mm} {r.pressure_class} (OD{r.od_mm}/PCD{r.pcd_mm})
                        </option>
                      )
                    }
                  )}
                </select>
              </div>
            </div>

            <div className="rounded-lg border border-border overflow-hidden">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>{zh ? '标准' : 'Standard'}</TableHead>
                    <TableHead>OD / PCD</TableHead>
                    <TableHead>{zh ? '孔数' : 'Bolts'}</TableHead>
                    <TableHead className="text-right">{zh ? '置信度' : 'Score'}</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {(flangeMatches || []).slice(0, 5).map((m: any, i: number) => (
                    <TableRow key={i}>
                      <TableCell className="font-medium text-xs">
                        {m.standard} {m.pressure_class}
                      </TableCell>
                      <TableCell className="tabular text-xs">
                        {m.od_mm} / {m.pcd_mm} mm
                      </TableCell>
                      <TableCell className="tabular text-xs">
                        {m.bolt_count}×Φ{m.bolt_hole_mm}
                      </TableCell>
                      <TableCell className="text-right">
                        <Badge variant={i === 0 ? 'default' : 'secondary'} className="tabular text-xs">
                          {m.match_score ?? m.confidence_pct ?? 99}%
                        </Badge>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          </div>

          <div className="space-y-3 lg:col-span-7">
            {collision && (
              <Alert variant={collision.direct_mate ? 'default' : 'destructive'}>
                {collision.direct_mate ? <CheckCircle2 className="h-4 w-4 text-emerald-500" /> : <AlertTriangle className="h-4 w-4" />}
                <AlertTitle>
                  {collision.direct_mate
                    ? zh ? '法兰螺栓孔兼容 — 可直接对装' : 'BOLT PATTERN COMPATIBLE'
                    : zh ? '螺栓孔干涉预警 — 严禁强行对装！' : 'BOLT-HOLE COLLISION DETECTED'}
                </AlertTitle>
                <AlertDescription className="text-xs">
                  ΔOD = {collision.od_delta_mm} mm · ΔPCD = {collision.pcd_delta_mm} mm · {collision.summary}
                </AlertDescription>
              </Alert>
            )}
            <div
              className="flex items-center justify-center rounded-xl border border-border bg-muted/20 p-3 [&>svg]:max-h-[300px] [&>svg]:w-full"
              dangerouslySetInnerHTML={{ __html: collisionSvg }}
            />
          </div>
        </CardContent>
      </Card>

      {/* Competing Quote Anti-Thinning Audit + Multi-Acid Dew Point */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between gap-2">
              <CardTitle className="flex items-center gap-2 text-base">
                <Scale className="h-4 w-4 text-primary" />
                {zh ? '两家供应商报价防偷料/偷薄过磅审计' : 'Competing Quote Anti-Thinning Mass Audit'}
              </CardTitle>
              {audit && (
                <Badge variant={Math.abs(audit.mass_delta_pct || 0) > 8 ? 'destructive' : 'secondary'} className="tabular">
                  {audit.mass_delta_kg >= 0 ? '+' : ''}
                  {audit.mass_delta_kg} kg ({audit.mass_delta_pct}%)
                </Badge>
              )}
            </div>
            <CardDescription>
              {zh ? '对比当前设计（报价 A）与低价竞品（报价 B）的裸芯纯金属理论净重，识破减排、偷薄壁厚与稀片距。' : 'Compare baseline Quote A against suspect lower-price Quote B bare-core metal mass.'}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div>
                <Label className="text-xs">{zh ? '报价B 排数' : 'B Rows'}</Label>
                <Input
                  type="number"
                  value={quoteB.rows}
                  onChange={(e) => setQuoteB((p: any) => ({ ...p, rows: Number(e.target.value) }))}
                />
              </div>
              <div>
                <Label className="text-xs">{zh ? '报价B 壁厚(mm)' : 'B Wall (mm)'}</Label>
                <Input
                  type="number"
                  step="0.1"
                  value={quoteB.wall}
                  onChange={(e) => setQuoteB((p: any) => ({ ...p, wall: Number(e.target.value) }))}
                />
              </div>
              <div>
                <Label className="text-xs">{zh ? '报价B 材质' : 'B Alloy'}</Label>
                <select
                  value={quoteB.mat}
                  onChange={(e) => setQuoteB((p: any) => ({ ...p, mat: e.target.value }))}
                  className="flex h-9 w-full rounded-md border border-input bg-background px-2 text-xs text-foreground"
                >
                  {SHOP_5ALLOY_KEYS.map((k: string) => (
                    <option key={k} value={k}>
                      {k}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <Label className="text-xs">{zh ? '报价B 片距(mm)' : 'B Fin Pitch'}</Label>
                <Input
                  type="number"
                  step="0.2"
                  value={quoteB.finPitch}
                  onChange={(e) => setQuoteB((p: any) => ({ ...p, finPitch: Number(e.target.value) }))}
                />
              </div>
            </div>

            <div className="h-[220px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={massChartData} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="name" tick={{ fontSize: 12, fill: 'var(--muted-foreground)' }} />
                  <YAxis tick={{ fontSize: 12, fill: 'var(--muted-foreground)' }} unit="kg" />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: 'var(--popover)',
                      border: '1px solid var(--border)',
                      borderRadius: '8px',
                      color: 'var(--popover-foreground)',
                      fontSize: '12px',
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: '12px' }} />
                  <Bar isAnimationActive={false} dataKey={zh ? '基管重 (kg)' : 'Tubes (kg)'} fill="var(--chart-1)" radius={[4, 4, 0, 0]} />
                  <Bar isAnimationActive={false} dataKey={zh ? '翅片重 (kg)' : 'Fins (kg)'} fill="var(--chart-2)" radius={[4, 4, 0, 0]} />
                  <Bar isAnimationActive={false} dataKey={zh ? '总净重 (kg)' : 'Total (kg)'} fill="var(--chart-3)" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>

            {audit?.verdict && (
              <div className="rounded-lg border border-border bg-muted/30 p-3 text-xs leading-relaxed">
                <strong className="text-foreground">{zh ? '防偷料审计结论：' : 'Audit Verdict: '}</strong>
                <span className="text-muted-foreground">{audit.verdict}</span>
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between gap-2">
              <CardTitle className="flex items-center gap-2 text-base">
                {scopeRes?.within_atmospheric_scope ? (
                  <ShieldCheck className="h-4 w-4 text-emerald-500" />
                ) : (
                  <ShieldAlert className="h-4 w-4 text-destructive" />
                )}
                {zh ? '多酸露点腐蚀核算与常压红线守卫' : 'Multi-Acid Dew Point & Atmospheric Scope Guard'}
              </CardTitle>
              <Badge variant={scopeRes?.within_atmospheric_scope ? 'secondary' : 'destructive'}>
                {scopeRes?.within_atmospheric_scope ? '< 0.1 MPa PASS' : '>= 0.1 MPa STATUTORY'}
              </Badge>
            </div>
            <CardDescription>
              {zh ? 'Verhoff-Banchero 硫酸露点 + HCl 露点 + 氯离子点蚀边界（锁定 5 材质白名单与常压 <0.1 MPa 红线）。' : 'Verhoff-Banchero H2SO4 & HCl dew point + chloride pitting & <0.1 MPa scope gate.'}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
              <div>
                <Label className="text-xs">H₂O (vol%)</Label>
                <Input
                  type="number"
                  step="0.5"
                  value={corrInputs.h2o}
                  onChange={(e) => setCorrInputs((p: any) => ({ ...p, h2o: Number(e.target.value) }))}
                />
              </div>
              <div>
                <Label className="text-xs">SO₃ (ppmv)</Label>
                <Input
                  type="number"
                  value={corrInputs.so3}
                  onChange={(e) => setCorrInputs((p: any) => ({ ...p, so3: Number(e.target.value) }))}
                />
              </div>
              <div>
                <Label className="text-xs">HCl (ppmv)</Label>
                <Input
                  type="number"
                  value={corrInputs.hcl}
                  onChange={(e) => setCorrInputs((p: any) => ({ ...p, hcl: Number(e.target.value) }))}
                />
              </div>
              <div>
                <Label className="text-xs">{zh ? '最低壁温 (°C)' : 'Cold Wall (°C)'}</Label>
                <Input
                  type="number"
                  value={corrInputs.wallTemp}
                  onChange={(e) => setCorrInputs((p: any) => ({ ...p, wallTemp: Number(e.target.value) }))}
                />
              </div>
              <div>
                <Label className="text-xs">{zh ? '氯离子 (ppm)' : 'Chloride (ppm)'}</Label>
                <Input
                  type="number"
                  value={corrInputs.chloride}
                  onChange={(e) => setCorrInputs((p: any) => ({ ...p, chloride: Number(e.target.value) }))}
                />
              </div>
              <div>
                <Label className="text-xs">{zh ? '设计压力 (MPa)' : 'Design P (MPa)'}</Label>
                <Input
                  type="number"
                  step="0.01"
                  value={corrInputs.designPress}
                  onChange={(e) => setCorrInputs((p: any) => ({ ...p, designPress: Number(e.target.value) }))}
                />
              </div>
            </div>

            {corrRes && (
              <div className="grid grid-cols-3 gap-2.5">
                <div className="rounded-lg border border-border bg-muted/30 p-2.5">
                  <div className="text-[11px] text-muted-foreground">H₂SO₄ Dew Point</div>
                  <div className="tabular text-lg font-bold text-amber-500">{corrRes.h2so4_dew_point_c ?? '--'} °C</div>
                </div>
                <div className="rounded-lg border border-border bg-muted/30 p-2.5">
                  <div className="text-[11px] text-muted-foreground">HCl / H₂O DP</div>
                  <div className="tabular text-lg font-bold">
                    {corrRes.hcl_dew_point_c ?? '--'} / {corrRes.water_dew_point_c ?? '--'} °C
                  </div>
                </div>
                <div className="rounded-lg border border-border bg-muted/30 p-2.5">
                  <div className="text-[11px] text-muted-foreground">{zh ? '推荐 5 材质' : 'Recommended Alloy'}</div>
                  <div className="text-lg font-bold text-primary">{corrRes.recommended_material || '--'}</div>
                </div>
              </div>
            )}

            {corrRes?.rationale && (
              <div className="rounded-lg border border-border bg-muted/30 p-3 text-xs text-muted-foreground">
                {corrRes.rationale}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
