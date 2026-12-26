import React, { useMemo, useState } from 'react'
import { Download, Layers, Scissors, ShieldCheck, Wrench } from 'lucide-react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import {
  SHOP_5ALLOY_KEYS,
  calcWeldingWpsCard,
  generateCaliperGaugeCard,
  generateCncDrillingGcode,
  generateCoilDxf,
  generateCoilScad,
  generateCoilStep,
  generateCoilStl,
  generatePressureTestRecord,
  generateSkipWeldingPlan,
  generateWeighbridgeSheet,
  optimizeCuttingStock1d,
  validateStepAp214,
} from '@/lib/kernel'
import { downloadTextFile } from '@/lib/download'

interface WorkshopPanelProps {
  lang: 'en' | 'zh'
  specA: Record<string, any>
  topFlange: any
  bareMassKg: number
  strict5AlloyMode: boolean
}

export function WorkshopPanel({
  lang,
  specA,
  topFlange,
  bareMassKg,
  strict5AlloyMode,
}: WorkshopPanelProps) {
  const zh = lang === 'zh'
  const [nestText, setNestText] = useState('TUBE-MAIN,2400,4\nHEADER-PIPE,1180,4\nTIE-ROD,850,4\nBAFFLE-BRACE,1450,2')
  const [stockLen, setStockLen] = useState(6000)
  const [kerf, setKerf] = useState(4.0)
  const [minOffcut, setMinOffcut] = useState(300)
  const [wpsTubeMat, setWpsTubeMat] = useState('316L')
  const [wpsBaseMat, setWpsBaseMat] = useState('20#')
  const [wpsProcess, setWpsProcess] = useState('TIG')
  const [cncThk, setCncThk] = useState(22)
  const [cncMat, setCncMat] = useState('304')
  const [wbMeasured, setWbMeasured] = useState('')
  const [wbTag, setWbTag] = useState('HX-COIL-01')

  const stepBundle = useMemo(() => {
    try {
      const txt = generateCoilStep(specA, topFlange || null)
      const val = validateStepAp214(txt)
      return { ok: true, txt, val }
    } catch (e: any) {
      return { ok: false, error: e.message }
    }
  }, [specA, topFlange])

  const nestRes = useMemo(() => {
    try {
      const demands = nestText
        .trim()
        .split(/\r?\n/)
        .filter(Boolean)
        .map((ln) => {
          const [part_id, l, q] = ln.split(',').map((s) => s.trim())
          return { part_id, length_mm: Number(l), qty: Number(q) }
        })
      return { ok: true, data: optimizeCuttingStock1d(demands, stockLen, kerf, minOffcut) }
    } catch (e: any) {
      return { ok: false, error: e.message }
    }
  }, [nestText, stockLen, kerf, minOffcut])

  const skipRes = useMemo(() => {
    const holes: Array<{ x: number; y: number; d: number }> = []
    const pitch = Number(specA.tube_pitch_mm || 50)
    const od = Number(specA.tube_od_mm || 21.3)
    for (let r = -2; r <= 2; r++) {
      for (let c = -2; c <= 2; c++) {
        const x = c * pitch + (Math.abs(r) % 2 === 1 ? pitch * 0.5 : 0)
        const y = r * pitch * 0.8660254
        if (Math.hypot(x, y) <= pitch * 2.45) {
          holes.push({ x: Number(x.toFixed(2)), y: Number(y.toFixed(2)), d: Number((od + 0.3).toFixed(2)) })
        }
      }
    }
    return generateSkipWeldingPlan(holes, 1, 150, 2)
  }, [specA.tube_pitch_mm, specA.tube_od_mm])

  const wpsRes = useMemo(() => {
    try {
      return calcWeldingWpsCard({
        tube_material: wpsTubeMat,
        sheet_or_shell_material: wpsBaseMat,
        tube_od_mm: Number(specA.tube_od_mm || 21.3),
        tube_count: 48,
        tube_wall_mm: Number(specA.tube_wall_mm || 2.0),
        process: wpsProcess,
        strict_5alloy_mode: strict5AlloyMode,
      })
    } catch {
      return null
    }
  }, [wpsTubeMat, wpsBaseMat, wpsProcess, specA.tube_od_mm, specA.tube_wall_mm, strict5AlloyMode])

  const cncRes = useMemo(() => {
    try {
      const nB = Number(topFlange?.bolt_count || 8)
      const rPcd = 0.5 * Number(topFlange?.pcd_mm || 180)
      const dH = Number(topFlange?.bolt_hole_mm || 18)
      const holes = Array.from({ length: nB }, (_, i) => ({
        x: Number((rPcd * Math.cos((2 * Math.PI * (i + 0.5)) / nB)).toFixed(3)),
        y: Number((rPcd * Math.sin((2 * Math.PI * (i + 0.5)) / nB)).toFixed(3)),
        d: dH,
      }))
      return generateCncDrillingGcode({
        holes,
        plate_thickness_mm: cncThk,
        material: cncMat,
        optimize_path: true,
      })
    } catch {
      return null
    }
  }, [topFlange, cncThk, cncMat])

  const wbRes = useMemo(() => {
    const meas = wbMeasured.trim() === '' ? null : Number(wbMeasured)
    return generateWeighbridgeSheet({
      theoretical_mass_kg: Math.max(1, bareMassKg || 146.8),
      measured_mass_kg: Number.isFinite(meas as number) ? meas : null,
      tolerance_pct: 3.0,
      equipment_tag: wbTag,
    })
  }, [bareMassKg, wbMeasured, wbTag])

  const ptRes = useMemo(
    () =>
      generatePressureTestRecord({
        equipment_name: wbTag,
        design_pressure_mpa: 0.08,
        test_mode: 'hydrostatic',
        hold_time_min: 30,
      }),
    [wbTag]
  )

  const gaugeRes = useMemo(() => generateCaliperGaugeCard('coil', specA), [specA])

  return (
    <div className="space-y-6">
      {/* STEP AP214 & Multi-Format Production CAD Bar */}
      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2 pb-3">
          <div>
            <CardTitle className="flex items-center gap-2 text-lg">
              <Layers className="h-5 w-5 text-primary" />
              {zh ? 'ISO 10303-21 AP214 多实体 .STEP 与车间全套 CAM 交付包' : 'ISO 10303-21 AP214 Multi-Solid .STEP & Production CAM Pack'}
            </CardTitle>
            <CardDescription>
              {zh ? '零外部 CAD 软件依赖，浏览器与桌面端同步生成真 B-Rep 实体与下料/跳焊/多工序 CNC 工艺文件。' : 'Zero-CAD-seat shop-floor deliverables synchronized live with active sizing geometry.'}
            </CardDescription>
          </div>
          {stepBundle.ok && (
            <Badge id="wsStepBadge" className="tabular">
              AP214 VALID · {stepBundle.val.solid_count} solids · res {stepBundle.val.max_vertex_residual_mm} mm
            </Badge>
          )}
        </CardHeader>
        <CardContent className="flex flex-wrap gap-2">
          <Button
            size="sm"
            disabled={!stepBundle.ok}
            onClick={() => stepBundle.ok && downloadTextFile('open-hx-coil-ap214.step', stepBundle.txt, 'application/step', lang)}
          >
            <Download className="mr-1.5 h-3.5 w-3.5" />
            Coil .STEP (AP214)
          </Button>
          <Button
            size="sm"
            variant="outline"
            onClick={() => downloadTextFile('open-hx-coil-r12.dxf', generateCoilDxf(specA), 'application/dxf', lang)}
          >
            <Download className="mr-1.5 h-3.5 w-3.5" />
            R12 .DXF
          </Button>
          <Button
            size="sm"
            variant="outline"
            onClick={() => downloadTextFile('open-hx-coil-watertight.stl', generateCoilStl(specA), 'model/stl', lang)}
          >
            <Download className="mr-1.5 h-3.5 w-3.5" />
            2-Manifold .STL
          </Button>
          <Button
            size="sm"
            variant="outline"
            onClick={() => downloadTextFile('open-hx-coil.scad', generateCoilScad(specA, topFlange), 'text/plain', lang)}
          >
            <Download className="mr-1.5 h-3.5 w-3.5" />
            OpenSCAD .SCAD
          </Button>
        </CardContent>
      </Card>

      {/* Clean Tabbed Workshop CAM Modules */}
      <Tabs defaultValue="nesting" className="space-y-4">
        <TabsList className="grid w-full grid-cols-2 sm:grid-cols-5">
          <TabsTrigger value="nesting">{zh ? '6m 最优排料' : '6m Nesting'}</TabsTrigger>
          <TabsTrigger value="skipweld">{zh ? '对角跳焊路径' : 'Skip-Weld SVG'}</TabsTrigger>
          <TabsTrigger value="cnc">{zh ? '多工序 CNC .nc' : 'Multi-Op CNC'}</TabsTrigger>
          <TabsTrigger value="wps">{zh ? 'ER309L 焊卡 WPS' : 'WPS Card'}</TabsTrigger>
          <TabsTrigger value="qc">{zh ? '地磅±3% / 试压 / 卡尺' : 'Weighbridge & QC'}</TabsTrigger>
        </TabsList>

        <TabsContent value="nesting">
          <Card>
            <CardContent className="grid gap-6 pt-6 lg:grid-cols-12">
              <div className="space-y-3 lg:col-span-4">
                <div className="grid grid-cols-3 gap-2">
                  <div>
                    <Label className="text-xs">Stock (mm)</Label>
                    <Input type="number" value={stockLen} onChange={(e) => setStockLen(Number(e.target.value))} />
                  </div>
                  <div>
                    <Label className="text-xs">Kerf (mm)</Label>
                    <Input type="number" step="0.5" value={kerf} onChange={(e) => setKerf(Number(e.target.value))} />
                  </div>
                  <div>
                    <Label className="text-xs">Offcut (mm)</Label>
                    <Input type="number" value={minOffcut} onChange={(e) => setMinOffcut(Number(e.target.value))} />
                  </div>
                </div>
                <div>
                  <Label className="text-xs">{zh ? '下料需求 (零件,长度mm,数量)' : 'Cut Demands (part,mm,qty)'}</Label>
                  <Textarea rows={5} value={nestText} onChange={(e) => setNestText(e.target.value)} className="mt-1 font-mono text-xs" />
                </div>
                {nestRes.ok && (
                  <div className="flex gap-2">
                    <Button size="sm" onClick={() => downloadTextFile('6m_nesting.csv', nestRes.data.csv_text, 'text/csv', lang)}>
                      <Download className="mr-1.5 h-3.5 w-3.5" /> .CSV
                    </Button>
                    <Button size="sm" variant="outline" onClick={() => downloadTextFile('6m_nesting.svg', nestRes.data.svg_text, 'image/svg+xml', lang)}>
                      <Download className="mr-1.5 h-3.5 w-3.5" /> .SVG
                    </Button>
                  </div>
                )}
              </div>
              <div className="space-y-3 lg:col-span-8">
                {nestRes.ok && (
                  <>
                    <div className="grid grid-cols-3 gap-3">
                      <div className="rounded-lg border border-border bg-muted/30 p-2.5">
                        <div className="text-[11px] text-muted-foreground">{zh ? '需 6m 原料根数' : '6m Stock Bars'}</div>
                        <div className="tabular text-lg font-bold">{nestRes.data.bars_required} bars</div>
                      </div>
                      <div className="rounded-lg border border-border bg-muted/30 p-2.5">
                        <div className="text-[11px] text-muted-foreground">{zh ? '利用率 / 废料率' : 'Utilization / Scrap'}</div>
                        <div className="tabular text-lg font-bold text-emerald-500">
                          {nestRes.data.utilization_pct}% / {nestRes.data.offcut_scrap_pct}%
                        </div>
                      </div>
                      <div className="rounded-lg border border-border bg-muted/30 p-2.5">
                        <div className="text-[11px] text-muted-foreground">{zh ? '可复用余料' : 'Reusable Offcuts'}</div>
                        <div className="tabular text-lg font-bold">{nestRes.data.reusable_offcut_count} pcs</div>
                      </div>
                    </div>
                    <div
                      id="nestSvgBox"
                      className="rounded-xl border border-border bg-white p-3 dark:bg-zinc-950 [&>svg]:w-full [&>svg]:h-auto"
                      dangerouslySetInnerHTML={{ __html: nestRes.data.svg_text }}
                    />
                  </>
                )}
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="skipweld">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-3">
              <div>
                <CardTitle className="text-base">{zh ? '管板对角防变形跳焊路线 (Q1 → Q3 → Q2 → Q4)' : 'Symmetric Diagonal Skip-Welding Sequence'}</CardTitle>
                <CardDescription>
                  {skipRes.total_joints} joints · Min jump {skipRes.min_jump_mm} mm · Avg jump {skipRes.avg_jump_mm} mm · Max interpass {skipRes.interpass_max_c}°C
                </CardDescription>
              </div>
              <Button size="sm" variant="outline" onClick={() => downloadTextFile('skip_welding_plan.svg', skipRes.svg_text, 'image/svg+xml', lang)}>
                <Download className="mr-1.5 h-3.5 w-3.5" /> .SVG
              </Button>
            </CardHeader>
            <CardContent>
              <div
                id="skipWeldSvgBox"
                className="mx-auto max-w-2xl rounded-xl border border-border bg-white p-4 dark:bg-zinc-950 [&>svg]:w-full [&>svg]:h-auto"
                dangerouslySetInnerHTML={{ __html: skipRes.svg_text }}
              />
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="cnc">
          <Card>
            <CardContent className="grid gap-6 pt-6 lg:grid-cols-12">
              <div className="space-y-3 lg:col-span-5">
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <Label className="text-xs">{zh ? '板厚 (mm)' : 'Plate Thk (mm)'}</Label>
                    <Input type="number" value={cncThk} onChange={(e) => setCncThk(Number(e.target.value))} />
                  </div>
                  <div>
                    <Label className="text-xs">{zh ? '被加工材质' : 'Material'}</Label>
                    <select value={cncMat} onChange={(e) => setCncMat(e.target.value)} className="flex h-9 w-full rounded-md border border-input bg-background px-2 text-xs">
                      {SHOP_5ALLOY_KEYS.map((k: string) => <option key={k} value={k}>{k}</option>)}
                    </select>
                  </div>
                </div>
                {cncRes && (
                  <>
                    <div className="rounded-lg border border-border bg-muted/30 p-3 text-xs tabular space-y-1">
                      <div className="flex justify-between"><span className="text-muted-foreground">Operations</span><strong>T01 G81 → T02 G83 → T03 Chamfer</strong></div>
                      <div className="flex justify-between"><span className="text-muted-foreground">Cycle Time</span><strong className="text-primary">{cncRes.estimated_cycle_min ?? '--'} min</strong></div>
                      <div className="flex justify-between"><span className="text-muted-foreground">Rapid Saved</span><strong>{cncRes.travel_saved_pct}%</strong></div>
                    </div>
                    {cncRes.ordered_holes?.length > 0 && (
                      <div id="cncToolpathSvg" className="rounded-xl border border-border bg-zinc-950 p-3">
                        <svg viewBox="-140 -140 280 280" className="mx-auto max-h-48 w-full">
                          <line x1="-130" y1="0" x2="130" y2="0" stroke="#334155" strokeWidth="0.8" strokeDasharray="3 3" />
                          <line x1="0" y1="-130" x2="0" y2="130" stroke="#334155" strokeWidth="0.8" strokeDasharray="3 3" />
                          <polyline
                            fill="none"
                            stroke="#f59e0b"
                            strokeWidth="1.4"
                            strokeDasharray="4 2"
                            points={cncRes.ordered_holes
                              .map((h: any) => {
                                const maxR = Math.max(100, ...cncRes.ordered_holes.map((p: any) => Math.hypot(p.x, p.y)))
                                const s = 108 / maxR
                                return `${(h.x * s).toFixed(1)},${(-h.y * s).toFixed(1)}`
                              })
                              .join(' ')}
                          />
                          {cncRes.ordered_holes.map((h: any, idx: number) => {
                            const maxR = Math.max(100, ...cncRes.ordered_holes.map((p: any) => Math.hypot(p.x, p.y)))
                            const s = 108 / maxR
                            const cx = h.x * s
                            const cy = -h.y * s
                            return (
                              <g key={idx}>
                                <circle cx={cx} cy={cy} r="7" fill="#3b82f6" fillOpacity="0.28" stroke="#60a5fa" strokeWidth="1.5" />
                                <text x={cx} y={cy + 3} textAnchor="middle" fill="#f8fafc" fontSize="8" fontFamily="monospace">
                                  {idx + 1}
                                </text>
                              </g>
                            )
                          })}
                        </svg>
                      </div>
                    )}
                    <Button size="sm" onClick={() => downloadTextFile('fanuc_drilling_multiop.nc', cncRes.gcode_text, 'text/plain', lang)}>
                      <Download className="mr-1.5 h-3.5 w-3.5" /> Download .NC G-Code
                    </Button>
                  </>
                )}
              </div>
              <div className="lg:col-span-7">
                <pre className="max-h-[340px] overflow-auto rounded-xl border border-border bg-zinc-950 p-4 font-mono text-xs text-zinc-100">
                  {cncRes?.gcode_text || 'No CNC output'}
                </pre>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="wps">
          <Card>
            <CardContent className="grid gap-6 pt-6 lg:grid-cols-12">
              <div className="space-y-3 lg:col-span-4">
                <div>
                  <Label className="text-xs">{zh ? '管子材质' : 'Tube Alloy'}</Label>
                  <select value={wpsTubeMat} onChange={(e) => setWpsTubeMat(e.target.value)} className="mt-1 flex h-9 w-full rounded-md border border-input bg-background px-2 text-xs">
                    {SHOP_5ALLOY_KEYS.map((k: string) => <option key={k} value={k}>{k}</option>)}
                  </select>
                </div>
                <div>
                  <Label className="text-xs">{zh ? '管板/壳体材质' : 'Tubesheet Alloy'}</Label>
                  <select value={wpsBaseMat} onChange={(e) => setWpsBaseMat(e.target.value)} className="mt-1 flex h-9 w-full rounded-md border border-input bg-background px-2 text-xs">
                    {SHOP_5ALLOY_KEYS.map((k: string) => <option key={k} value={k}>{k}</option>)}
                  </select>
                </div>
                <div>
                  <Label className="text-xs">{zh ? '焊接工艺' : 'Process'}</Label>
                  <select value={wpsProcess} onChange={(e) => setWpsProcess(e.target.value)} className="mt-1 flex h-9 w-full rounded-md border border-input bg-background px-2 text-xs">
                    <option value="TIG">TIG (GTAW)</option>
                    <option value="SAW">SAW</option>
                    <option value="SMAW">SMAW</option>
                  </select>
                </div>
                {wpsRes && (
                  <Button size="sm" onClick={() => downloadTextFile('WPS_Card.txt', wpsRes.card_text, 'text/plain', lang)}>
                    <Download className="mr-1.5 h-3.5 w-3.5" /> Download WPS .TXT
                  </Button>
                )}
              </div>
              <div className="lg:col-span-8">
                <pre className="max-h-[340px] overflow-auto rounded-xl border border-border bg-muted/30 p-4 font-mono text-xs">
                  {wpsRes?.card_text || ''}
                </pre>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="qc">
          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader className="flex flex-row items-center justify-between pb-3">
                <CardTitle className="text-base">{zh ? '地磅 ±3% 净重验收单' : 'Weighbridge ±3% Acceptance Sheet'}</CardTitle>
                <Badge variant={wbRes.weighbridge_alert === 'UNDERWEIGHT_ALERT' ? 'destructive' : 'secondary'}>
                  {wbRes.weighbridge_alert}
                </Badge>
              </CardHeader>
              <CardContent className="space-y-3">
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <Label className="text-xs">Tag</Label>
                    <Input value={wbTag} onChange={(e) => setWbTag(e.target.value)} />
                  </div>
                  <div>
                    <Label className="text-xs">{zh ? '过磅实测净重 (kg)' : 'Measured Scale Mass (kg)'}</Label>
                    <Input type="number" placeholder="Optional" value={wbMeasured} onChange={(e) => setWbMeasured(e.target.value)} />
                  </div>
                </div>
                <pre id="weighbridgePreview" className="max-h-56 overflow-auto rounded-lg border border-border bg-muted/30 p-3 font-mono text-xs">
                  {wbRes.sheet_text}
                </pre>
                <Button size="sm" variant="outline" onClick={() => downloadTextFile('Weighbridge_Sheet.txt', wbRes.sheet_text, 'text/plain', lang)}>
                  <Download className="mr-1.5 h-3.5 w-3.5" /> .TXT
                </Button>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="text-base">{zh ? '试压保压记录与卡尺 GO/NO-GO 检具卡' : 'Pressure Test & Caliper GO/NO-GO Card'}</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                <pre className="max-h-40 overflow-auto rounded-lg border border-border bg-muted/30 p-3 font-mono text-xs">
                  {ptRes.record_text}
                </pre>
                <Button size="sm" variant="outline" onClick={() => downloadTextFile('Pressure_Test_Record.txt', ptRes.record_text, 'text/plain', lang)}>
                  <Download className="mr-1.5 h-3.5 w-3.5" /> {zh ? '下载试压表 .TXT' : 'Pressure Test .TXT'}
                </Button>
                <pre className="max-h-40 overflow-auto rounded-lg border border-border bg-muted/30 p-3 font-mono text-xs">
                  {gaugeRes.card_text}
                </pre>
                <Button size="sm" variant="outline" onClick={() => downloadTextFile('Caliper_Gauge_Card.txt', gaugeRes.card_text, 'text/plain', lang)}>
                  <Download className="mr-1.5 h-3.5 w-3.5" /> {zh ? '下载卡尺检具卡 .TXT' : 'Caliper Card .TXT'}
                </Button>
              </CardContent>
            </Card>
          </div>
        </TabsContent>
      </Tabs>
    </div>
  )
}
