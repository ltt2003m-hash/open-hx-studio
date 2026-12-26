import React, { useMemo, useState } from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  Compass,
  Download,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Wrench,
} from 'lucide-react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Switch } from '@/components/ui/switch'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import {
  GASKET_FACTORS,
  SHOP_5ALLOY_KEYS,
  calcExternalPressureBuckling,
  calcFlangeBoltGasketWaters,
  calcNozzleReinforcement,
  calcSaddleZickStress,
  calcTubesheetStressUhx,
  formatMechanicalCalcReport,
  recommendHeatExchangers,
} from '@/lib/kernel'
import { downloadTextFile } from '@/lib/download'
import type { HxProductType } from '@/components/Studio3DViewport'

interface MechanicalSelectorPanelProps {
  mode: 'selector' | 'mechanical'
  lang: 'en' | 'zh'
  onSelectProductForStudio?: (prod: HxProductType, tubeMat?: string, shellMat?: string) => void
}

export function MechanicalSelectorPanel({ mode, lang, onSelectProductForStudio }: MechanicalSelectorPanelProps) {
  const zh = lang === 'zh'

  // === Process-First 12-Type Auto-Selector State ===
  const [proc, setProc] = useState({
    hot_fluid: 'steam',
    cold_fluid: 'water',
    t_hot_in_c: 165,
    t_hot_out_c: 115,
    t_cold_in_c: 25,
    t_cold_out_c: 85,
    duty_kw: 650,
    design_pressure_mpa: 1.0,
    fouling_level: 'moderate',
    corrosive_acid: false,
    need_mech_clean: false,
    tube_material: '316L',
    shell_material: '304',
  })

  // === 5 Authoritative Mechanical Solvers State ===
  const [extIn, setExtIn] = useState({
    shell_od_mm: 616,
    shell_thickness_mm: 8,
    unsupported_length_mm: 3000,
    external_pressure_mpa: 0.1013,
    design_temp_c: 150,
    material: '304',
    corrosion_allowance_mm: 1.5,
  })
  const [nozIn, setNozIn] = useState({
    shell_id_mm: 600,
    shell_thickness_mm: 8,
    nozzle_od_mm: 219,
    nozzle_thickness_mm: 6,
    design_pressure_mpa: 1.2,
    design_temp_c: 150,
    shell_material: '304',
    nozzle_material: '304',
    weld_joint_efficiency: 0.85,
    corrosion_allowance_mm: 1.5,
  })
  const [tsIn, setTsIn] = useState({
    shell_id_mm: 600,
    shell_thickness_mm: 8,
    tube_od_mm: 25,
    tube_wall_mm: 2.0,
    tube_pitch_mm: 32,
    tube_count: 236,
    tube_length_mm: 3000,
    tubesheet_thickness_mm: 28,
    design_pressure_mpa: 1.0,
    t_tube_mean_c: 165,
    t_shell_mean_c: 65,
    tube_material: '316L',
    shell_material: '304',
    tubesheet_material: '304',
    unsupported_span_mm: 650,
    has_expansion_joint: false,
  })
  const [flIn, setFlIn] = useState({
    design_pressure_mpa: 1.6,
    gasket_od_mm: 142,
    gasket_id_mm: 118,
    bolt_count: 8,
    bolt_nom_dia_mm: 16,
    gasket_type: 'spiral_wound_ss_graphite',
  })
  const [sadIn, setSadIn] = useState({
    shell_od_mm: 616,
    shell_thickness_mm: 8,
    shell_tangent_length_mm: 3000,
    saddle_offset_a_mm: 600,
    flooded_mass_kg: 4200,
    design_temp_c: 150,
    shell_material: '304',
    saddle_width_mm: 200,
  })

  const recRes = useMemo(() => {
    try {
      return { ok: true, data: recommendHeatExchangers(proc) }
    } catch (e: any) {
      return { ok: false, error: e?.message || String(e), data: null }
    }
  }, [proc])

  const extRes = useMemo(() => {
    try {
      return { ok: true, data: calcExternalPressureBuckling(extIn) }
    } catch (e: any) {
      return { ok: false, error: e?.message }
    }
  }, [extIn])

  const nozRes = useMemo(() => {
    try {
      return { ok: true, data: calcNozzleReinforcement(nozIn) }
    } catch (e: any) {
      return { ok: false, error: e?.message }
    }
  }, [nozIn])

  const tsRes = useMemo(() => {
    try {
      return { ok: true, data: calcTubesheetStressUhx(tsIn) }
    } catch (e: any) {
      return { ok: false, error: e?.message }
    }
  }, [tsIn])

  const flRes = useMemo(() => {
    try {
      return { ok: true, data: calcFlangeBoltGasketWaters(flIn) }
    } catch (e: any) {
      return { ok: false, error: e?.message }
    }
  }, [flIn])

  const sadRes = useMemo(() => {
    try {
      return { ok: true, data: calcSaddleZickStress(sadIn) }
    } catch (e: any) {
      return { ok: false, error: e?.message }
    }
  }, [sadIn])

  if (mode === 'selector') {
    return (
      <div className="space-y-6">
        <Card>
          <CardHeader className="pb-4">
            <CardTitle className="flex items-center gap-2 text-lg">
              <Sparkles className="h-5 w-5 text-primary" />
              {zh ? '全品类 12 大工业换热器工艺向导自动选型引擎' : 'Process-First 12-Type Industrial HX Auto-Selector'}
            </CardTitle>
            <CardDescription>
              {zh
                ? '不懂机型代号也能选型：输入冷热介质、温度、热负荷、压力与清洗需求，系统基于热力学 LMTD、温差热膨胀、酸露点与承压边界，从 12 大主流工业机型中实时横评并推荐 Top 3 方案。'
                : 'Enter fluids, temperatures, duty, pressure, and fouling constraints; automatically ranks all 12 industrial HX families by physics, pressure limits, thermal expansion & cleanability.'}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-6">
              <div>
                <Label className="text-xs">{zh ? '热侧介质' : 'Hot Fluid'}</Label>
                <select value={proc.hot_fluid} onChange={(e) => setProc((p) => ({ ...p, hot_fluid: e.target.value }))} className="mt-1 flex h-9 w-full rounded-md border border-input bg-background px-2 text-xs">
                  <option value="steam">{zh ? '饱和蒸汽' : 'Steam'}</option>
                  <option value="thermal_oil">{zh ? '高温导热油' : 'Thermal Oil'}</option>
                  <option value="water">{zh ? '工艺热水' : 'Hot Water'}</option>
                  <option value="flue_gas">{zh ? '锅炉/窑炉烟气' : 'Flue Gas'}</option>
                  <option value="air">{zh ? '热空气/工艺气' : 'Hot Air / Gas'}</option>
                  <option value="viscous_slurry">{zh ? '高粘/含固浆料' : 'Viscous Slurry'}</option>
                </select>
              </div>
              <div>
                <Label className="text-xs">{zh ? '冷侧介质' : 'Cold Fluid'}</Label>
                <select value={proc.cold_fluid} onChange={(e) => setProc((p) => ({ ...p, cold_fluid: e.target.value }))} className="mt-1 flex h-9 w-full rounded-md border border-input bg-background px-2 text-xs">
                  <option value="water">{zh ? '循环冷却水/工艺水' : 'Cooling / Process Water'}</option>
                  <option value="air">{zh ? '常温空气' : 'Ambient Air'}</option>
                  <option value="boiling_process">{zh ? '沸腾蒸发/重沸介质' : 'Boiling / Reboiler'}</option>
                  <option value="viscous_slurry">{zh ? '粘稠工艺料液' : 'Viscous Process Liquid'}</option>
                </select>
              </div>
              <div>
                <Label className="text-xs">{zh ? '热进 / 热出 (°C)' : 'Hot In / Out (°C)'}</Label>
                <div className="mt-1 grid grid-cols-2 gap-1">
                  <Input type="number" value={proc.t_hot_in_c} onChange={(e) => setProc((p) => ({ ...p, t_hot_in_c: Number(e.target.value) }))} className="h-9 px-2 text-xs tabular" />
                  <Input type="number" value={proc.t_hot_out_c} onChange={(e) => setProc((p) => ({ ...p, t_hot_out_c: Number(e.target.value) }))} className="h-9 px-2 text-xs tabular" />
                </div>
              </div>
              <div>
                <Label className="text-xs">{zh ? '冷进 / 冷出 (°C)' : 'Cold In / Out (°C)'}</Label>
                <div className="mt-1 grid grid-cols-2 gap-1">
                  <Input type="number" value={proc.t_cold_in_c} onChange={(e) => setProc((p) => ({ ...p, t_cold_in_c: Number(e.target.value) }))} className="h-9 px-2 text-xs tabular" />
                  <Input type="number" value={proc.t_cold_out_c} onChange={(e) => setProc((p) => ({ ...p, t_cold_out_c: Number(e.target.value) }))} className="h-9 px-2 text-xs tabular" />
                </div>
              </div>
              <div>
                <Label className="text-xs">{zh ? '换热量 (kW)' : 'Duty (kW)'}</Label>
                <Input type="number" step="50" value={proc.duty_kw} onChange={(e) => setProc((p) => ({ ...p, duty_kw: Number(e.target.value) }))} className="mt-1 h-9 tabular" />
              </div>
              <div>
                <Label className="text-xs">{zh ? '设计压力 (MPa)' : 'Design P (MPa)'}</Label>
                <Input type="number" step="0.1" value={proc.design_pressure_mpa} onChange={(e) => setProc((p) => ({ ...p, design_pressure_mpa: Number(e.target.value) }))} className="mt-1 h-9 tabular" />
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-5 rounded-xl border border-border bg-muted/25 px-4 py-3 text-xs">
              <div className="flex items-center gap-2">
                <Label className="text-xs">{zh ? '结垢程度：' : 'Fouling:'}</Label>
                <select value={proc.fouling_level} onChange={(e) => setProc((p) => ({ ...p, fouling_level: e.target.value }))} className="h-8 rounded-md border border-input bg-background px-2 text-xs">
                  <option value="clean">{zh ? '洁净流体' : 'Clean'}</option>
                  <option value="moderate">{zh ? '一般工业水/油' : 'Moderate'}</option>
                  <option value="heavy">{zh ? '重结垢/含固颗粒' : 'Heavy Fouling'}</option>
                </select>
              </div>
              <div className="flex items-center gap-2">
                <Switch checked={proc.corrosive_acid} onCheckedChange={(v) => setProc((p) => ({ ...p, corrosive_acid: v }))} />
                <span>{zh ? '含硫/酸露点腐蚀' : 'Acid Dew-Point Corrosion'}</span>
              </div>
              <div className="flex items-center gap-2">
                <Switch checked={proc.need_mech_clean} onCheckedChange={(v) => setProc((p) => ({ ...p, need_mech_clean: v }))} />
                <span>{zh ? '必须可拆机械清洗' : 'Require Mechanical Cleaning'}</span>
              </div>
              {recRes.ok && recRes.data && (
                <div className="ml-auto flex flex-wrap gap-2 font-mono">
                  <Badge variant="outline">LMTD = {recRes.data.lmtd_c}°C</Badge>
                  <Badge variant="outline">ΔT_avg = {recRes.data.dt_shell_tube_c}°C</Badge>
                  {recRes.data.temp_cross && <Badge variant="destructive">{zh ? '存在温度交叉' : 'Temp Cross'}</Badge>}
                </div>
              )}
            </div>

            {!recRes.ok && (
              <div className="rounded-lg border border-destructive/50 bg-destructive/10 p-3 text-xs text-destructive">
                {recRes.error}
              </div>
            )}

            {/* Top 3 Recommended Cards */}
            {recRes.ok && recRes.data && (
              <div className="grid gap-4 lg:grid-cols-3">
                {recRes.data.top3.map((item: any, idx: number) => (
                  <Card key={item.id} className={idx === 0 ? 'border-primary/70 bg-primary/5 shadow-md' : 'border-border'}>
                    <CardHeader className="pb-2.5">
                      <div className="flex items-center justify-between gap-2">
                        <Badge variant={idx === 0 ? 'default' : 'secondary'} className="font-mono text-[11px]">
                          #{idx + 1} · {item.score} pts
                        </Badge>
                        <Badge variant={item.eligible ? 'outline' : 'destructive'} className="text-[10px]">
                          {item.eligible ? (zh ? '边界合规' : 'ELIGIBLE') : zh ? '超界慎选' : 'OUT OF BOUNDS'}
                        </Badge>
                      </div>
                      <CardTitle className="mt-1.5 text-base">{zh ? item.name_zh : item.name_en}</CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-3 text-xs">
                      <div className="grid grid-cols-3 gap-2 text-center">
                        <div className="rounded-lg border border-border bg-background/70 p-2">
                          <div className="text-[10px] text-muted-foreground">Est. U</div>
                          <div className="tabular font-bold">{item.u_est_w_m2k}</div>
                        </div>
                        <div className="rounded-lg border border-border bg-background/70 p-2">
                          <div className="text-[10px] text-muted-foreground">{zh ? '估算面积' : 'Area'}</div>
                          <div className="tabular font-bold text-primary">{item.area_est_m2} m²</div>
                        </div>
                        <div className="rounded-lg border border-border bg-background/70 p-2">
                          <div className="text-[10px] text-muted-foreground">{zh ? '理论净重' : 'Est. Mass'}</div>
                          <div className="tabular font-bold">{item.est_mass_kg} kg</div>
                        </div>
                      </div>
                      <div className="space-y-1">
                        {(item.reasons || []).slice(0, 2).map((r: string, ri: number) => (
                          <div key={ri} className="flex items-start gap-1.5 text-[11px] text-emerald-600 dark:text-emerald-400">
                            <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                            <span>{r}</span>
                          </div>
                        ))}
                        {(item.warnings || []).slice(0, 2).map((w: string, wi: number) => (
                          <div key={wi} className="flex items-start gap-1.5 text-[11px] text-amber-600 dark:text-amber-400">
                            <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                            <span>{w}</span>
                          </div>
                        ))}
                      </div>
                      {onSelectProductForStudio && (
                        <Button
                          size="sm"
                          variant={idx === 0 ? 'default' : 'outline'}
                          className="w-full text-xs"
                          onClick={() => onSelectProductForStudio(item.id as HxProductType, item.recommended_tube_mat, item.recommended_shell_mat)}
                        >
                          <Compass className="mr-1.5 h-3.5 w-3.5" />
                          {zh ? '一键载入 3D 写实工作室' : 'Load in 3D PBR Studio'}
                        </Button>
                      )}
                    </CardContent>
                  </Card>
                ))}
              </div>
            )}

            {/* Complete 12-Type Comparison Matrix */}
            {recRes.ok && recRes.data && (
              <div className="rounded-xl border border-border overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>{zh ? '全部 12 大工业机型' : 'All 12 Industrial HX Types'}</TableHead>
                      <TableHead className="text-right">{zh ? '匹配分' : 'Score'}</TableHead>
                      <TableHead className="text-right">U (W/m²K)</TableHead>
                      <TableHead className="text-right">{zh ? '估算面积' : 'Est. Area'}</TableHead>
                      <TableHead className="text-right">{zh ? '估算净重' : 'Est. Mass'}</TableHead>
                      <TableHead className="text-right">{zh ? '耐压/耐温上限' : 'Max P / T'}</TableHead>
                      <TableHead className="text-right">{zh ? '操作' : 'Action'}</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody id="all12CatalogBody">
                    {recRes.data.all_12.map((item: any) => (
                      <TableRow key={item.id}>
                        <TableCell className="text-xs font-medium">
                          <div className="font-semibold">{zh ? item.name_zh : item.name_en}</div>
                          <div className="text-[11px] text-muted-foreground">{zh ? item.summary_zh : item.summary_en}</div>
                        </TableCell>
                        <TableCell className="tabular text-right font-mono text-xs font-bold">
                          <Badge variant={item.eligible ? 'secondary' : 'destructive'}>{item.score}</Badge>
                        </TableCell>
                        <TableCell className="tabular text-right font-mono text-xs">{item.u_est_w_m2k}</TableCell>
                        <TableCell className="tabular text-right font-mono text-xs">{item.area_est_m2} m²</TableCell>
                        <TableCell className="tabular text-right font-mono text-xs">{item.est_mass_kg} kg</TableCell>
                        <TableCell className="tabular text-right font-mono text-xs">
                          {item.max_p_mpa} MPa / {item.max_t_c}°C
                        </TableCell>
                        <TableCell className="text-right">
                          {onSelectProductForStudio && (
                            <Button
                              size="sm"
                              variant="ghost"
                              className="h-7 px-2 text-xs text-primary"
                              onClick={() => onSelectProductForStudio(item.id as HxProductType, item.recommended_tube_mat, item.recommended_shell_mat)}
                            >
                              {zh ? '切换 3D' : 'Inspect 3D'}
                            </Button>
                          )}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    )
  }

  // === MODE B: 5 AUTHORITATIVE PRESSURE-VESSEL & MECHANICAL INTEGRITY SOLVERS ===
  const allOk = extRes.ok && nozRes.ok && tsRes.ok && flRes.ok && sadRes.ok
  const handleExportMechReport = () => {
    if (!allOk) return
    const txt = formatMechanicalCalcReport(extRes.data, nozRes.data, tsRes.data, flRes.data, sadRes.data, 'HX-MECH-001')
    downloadTextFile('OpenHX_5_Mechanical_Integrity_Calculation_Sheet.txt', txt, 'text/plain;charset=utf-8', lang)
  }

  return (
    <div className="space-y-6">
      <Card className="border-primary/30">
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3 pb-3">
          <div>
            <CardTitle className="flex items-center gap-2 text-lg">
              <Wrench className="h-5 w-5 text-primary" />
              {zh ? '全套 5 大权威压力容器与结构力学计算引擎 (ASME VIII-1 / GB/T 150.3 / TEMA / Zick)' : 'Complete 5-Solver Mechanical Integrity Suite (ASME VIII-1 / GB/T 150.3 / TEMA / Zick)'}
            </CardTitle>
            <CardDescription className="text-xs">
              {zh
                ? '一次性补齐外压/真空失稳、大接管等面积补强、固定管板热膨胀拉脱与压曲、Waters 法兰垫片螺栓扭矩及 Zick 双鞍座局部应力 5 项核心强度计算。'
                : 'External pressure/vacuum buckling (UG-28), nozzle reinforcement (UG-37), tubesheet thermal/pull-out (UHX), Waters flange torque (App. 2), and Zick twin-saddle stress.'}
            </CardDescription>
          </div>
          <Button id="btnExportMechReport" size="sm" disabled={!allOk} onClick={handleExportMechReport}>
            <Download className="mr-1.5 h-3.5 w-3.5" />
            {zh ? '导出 5 项力学计算书 .TXT' : 'Export 5-Solver Report .TXT'}
          </Button>
        </CardHeader>
      </Card>

      <div className="grid gap-5 lg:grid-cols-2">
        {/* 1. External Pressure & Full Vacuum Buckling */}
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-3">
            <CardTitle className="text-sm font-bold">1. {zh ? '外压 / 全真空失稳屈曲 (UG-28 / GB150)' : 'External Pressure & Vacuum (UG-28)'}</CardTitle>
            {extRes.ok && (
              <Badge variant={extRes.data.passed ? 'secondary' : 'destructive'} className={extRes.data.passed ? 'text-emerald-600 dark:text-emerald-400' : ''}>
                {extRes.data.status}
              </Badge>
            )}
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="grid grid-cols-3 gap-2">
              <div><Label className="text-[11px]">Do (mm)</Label><Input type="number" value={extIn.shell_od_mm} onChange={(e) => setExtIn((p) => ({ ...p, shell_od_mm: Number(e.target.value) }))} className="h-8 text-xs" /></div>
              <div><Label className="text-[11px]">t_nom (mm)</Label><Input type="number" step="0.5" value={extIn.shell_thickness_mm} onChange={(e) => setExtIn((p) => ({ ...p, shell_thickness_mm: Number(e.target.value) }))} className="h-8 text-xs" /></div>
              <div><Label className="text-[11px]">L (mm)</Label><Input type="number" value={extIn.unsupported_length_mm} onChange={(e) => setExtIn((p) => ({ ...p, unsupported_length_mm: Number(e.target.value) }))} className="h-8 text-xs" /></div>
              <div><Label className="text-[11px]">P_ext (MPa)</Label><Input type="number" step="0.01" value={extIn.external_pressure_mpa} onChange={(e) => setExtIn((p) => ({ ...p, external_pressure_mpa: Number(e.target.value) }))} className="h-8 text-xs" /></div>
              <div><Label className="text-[11px]">Temp (°C)</Label><Input type="number" value={extIn.design_temp_c} onChange={(e) => setExtIn((p) => ({ ...p, design_temp_c: Number(e.target.value) }))} className="h-8 text-xs" /></div>
              <div>
                <Label className="text-[11px]">Alloy</Label>
                <select value={extIn.material} onChange={(e) => setExtIn((p) => ({ ...p, material: e.target.value }))} className="flex h-8 w-full rounded-md border border-input bg-background px-2 text-xs">
                  {SHOP_5ALLOY_KEYS.map((k: string) => <option key={k} value={k}>{k}</option>)}
                </select>
              </div>
            </div>
            {extRes.ok && (
              <div className="rounded-lg border border-border bg-muted/30 p-3 text-xs tabular space-y-1">
                <div className="flex justify-between"><span className="text-muted-foreground">{zh ? '临界失稳外压 P_cr' : 'Elastic P_cr'}</span><strong>{extRes.data.p_cr_elastic_mpa} MPa</strong></div>
                <div className="flex justify-between"><span className="text-muted-foreground">{zh ? '许用外压 [P]_e (SF=3)' : 'Allowable [P]_ext'}</span><strong className="text-primary">{extRes.data.allowable_ext_pressure_mpa} MPa (×{extRes.data.safety_margin})</strong></div>
                <div className="flex justify-between"><span className="text-muted-foreground">{zh ? '最大无加强圈跨距 L_max' : 'Max Unstiffened L'}</span><strong>{extRes.data.max_unstiffened_length_mm} mm ({zh ? `需加强圈 ${extRes.data.stiffener_rings_recommended} 道` : `${extRes.data.stiffener_rings_recommended} rings`})</strong></div>
              </div>
            )}
          </CardContent>
        </Card>

        {/* 2. Nozzle Opening Equal-Area Reinforcement */}
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-3">
            <CardTitle className="text-sm font-bold">2. {zh ? '大接管开孔等面积补强 (UG-37 / GB150)' : 'Nozzle Equal-Area Reinforcement (UG-37)'}</CardTitle>
            {nozRes.ok && (
              <Badge variant={nozRes.data.self_reinforced_pass ? 'secondary' : 'destructive'} className={nozRes.data.self_reinforced_pass ? 'text-emerald-600 dark:text-emerald-400' : ''}>
                {nozRes.data.status}
              </Badge>
            )}
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="grid grid-cols-3 gap-2">
              <div><Label className="text-[11px]">Shell Di (mm)</Label><Input type="number" value={nozIn.shell_id_mm} onChange={(e) => setNozIn((p) => ({ ...p, shell_id_mm: Number(e.target.value) }))} className="h-8 text-xs" /></div>
              <div><Label className="text-[11px]">Shell t (mm)</Label><Input type="number" step="0.5" value={nozIn.shell_thickness_mm} onChange={(e) => setNozIn((p) => ({ ...p, shell_thickness_mm: Number(e.target.value) }))} className="h-8 text-xs" /></div>
              <div><Label className="text-[11px]">Nozzle OD (mm)</Label><Input type="number" value={nozIn.nozzle_od_mm} onChange={(e) => setNozIn((p) => ({ ...p, nozzle_od_mm: Number(e.target.value) }))} className="h-8 text-xs" /></div>
              <div><Label className="text-[11px]">Nozzle t (mm)</Label><Input type="number" step="0.5" value={nozIn.nozzle_thickness_mm} onChange={(e) => setNozIn((p) => ({ ...p, nozzle_thickness_mm: Number(e.target.value) }))} className="h-8 text-xs" /></div>
              <div><Label className="text-[11px]">P (MPa)</Label><Input type="number" step="0.1" value={nozIn.design_pressure_mpa} onChange={(e) => setNozIn((p) => ({ ...p, design_pressure_mpa: Number(e.target.value) }))} className="h-8 text-xs" /></div>
              <div><Label className="text-[11px]">Temp (°C)</Label><Input type="number" value={nozIn.design_temp_c} onChange={(e) => setNozIn((p) => ({ ...p, design_temp_c: Number(e.target.value) }))} className="h-8 text-xs" /></div>
            </div>
            {nozRes.ok && (
              <div className="rounded-lg border border-border bg-muted/30 p-3 text-xs tabular space-y-1">
                <div className="flex justify-between"><span className="text-muted-foreground">{zh ? '所需补强面积 A_req' : 'Required A_req'}</span><strong>{nozRes.data.a_req_mm2} mm²</strong></div>
                <div className="flex justify-between"><span className="text-muted-foreground">{zh ? '有效面积 A1+A2+A3' : 'Available A1+A2+A3'}</span><strong className="text-primary">{nozRes.data.a_avail_mm2} mm² (×{nozRes.data.reinforcement_ratio})</strong></div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">{zh ? '自动反算补强圈规格' : 'Auto-Sized Pad'}</span>
                  <strong>{nozRes.data.self_reinforced_pass ? (zh ? '本体自补强免补强圈' : 'Self-Reinforced (No Pad)') : `OD ${nozRes.data.recommended_pad_od_mm} × ${nozRes.data.recommended_pad_thk_mm} mm`}</strong>
                </div>
              </div>
            )}
          </CardContent>
        </Card>

        {/* 3. Fixed Tubesheet Thermal Stress, Buckling & Pull-Out */}
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-3">
            <CardTitle className="text-sm font-bold">3. {zh ? '固定管板温差应力、压曲与拉脱 (TEMA / UHX)' : 'Fixed Tubesheet Thermal & Pull-Out (UHX)'}</CardTitle>
            {tsRes.ok && (
              <Badge variant={tsRes.data.passed ? 'secondary' : 'destructive'} className={tsRes.data.passed ? 'text-emerald-600 dark:text-emerald-400' : ''}>
                {tsRes.data.status}
              </Badge>
            )}
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="grid grid-cols-3 gap-2">
              <div><Label className="text-[11px]">T_tube (°C)</Label><Input type="number" value={tsIn.t_tube_mean_c} onChange={(e) => setTsIn((p) => ({ ...p, t_tube_mean_c: Number(e.target.value) }))} className="h-8 text-xs" /></div>
              <div><Label className="text-[11px]">T_shell (°C)</Label><Input type="number" value={tsIn.t_shell_mean_c} onChange={(e) => setTsIn((p) => ({ ...p, t_shell_mean_c: Number(e.target.value) }))} className="h-8 text-xs" /></div>
              <div><Label className="text-[11px]">t_ts (mm)</Label><Input type="number" value={tsIn.tubesheet_thickness_mm} onChange={(e) => setTsIn((p) => ({ ...p, tubesheet_thickness_mm: Number(e.target.value) }))} className="h-8 text-xs" /></div>
              <div><Label className="text-[11px]">Span l (mm)</Label><Input type="number" value={tsIn.unsupported_span_mm} onChange={(e) => setTsIn((p) => ({ ...p, unsupported_span_mm: Number(e.target.value) }))} className="h-8 text-xs" /></div>
              <div><Label className="text-[11px]">P (MPa)</Label><Input type="number" step="0.1" value={tsIn.design_pressure_mpa} onChange={(e) => setTsIn((p) => ({ ...p, design_pressure_mpa: Number(e.target.value) }))} className="h-8 text-xs" /></div>
              <div className="flex items-end pb-1 gap-2">
                <Switch checked={tsIn.has_expansion_joint} onCheckedChange={(v) => setTsIn((p) => ({ ...p, has_expansion_joint: v }))} />
                <span className="text-[11px] font-medium">{zh ? '加膨胀节' : 'Bellows'}</span>
              </div>
            </div>
            {tsRes.ok && (
              <div className="rounded-lg border border-border bg-muted/30 p-3 text-xs tabular space-y-1">
                <div className="flex justify-between"><span className="text-muted-foreground">{zh ? '管板所需最小厚度 t_ts' : 'Required t_ts'}</span><strong>{tsRes.data.t_ts_req_mm} mm ({zh ? '实配' : 'prov'} {tsRes.data.t_ts_provided_mm} mm)</strong></div>
                <div className="flex justify-between"><span className="text-muted-foreground">{zh ? '管壳自由膨胀差 ΔL' : 'Differential ΔL'}</span><strong>{tsRes.data.delta_l_thermal_mm} mm</strong></div>
                <div className="flex justify-between"><span className="text-muted-foreground">{zh ? '管轴向应力 σ_t / 许用' : 'Tube Stress / Allow'}</span><strong className={tsRes.data.tube_stress_pass ? 'text-emerald-500' : 'text-destructive'}>{tsRes.data.sigma_tube_mpa} / {tsRes.data.sigma_allow_mpa} MPa</strong></div>
                <div className="flex justify-between"><span className="text-muted-foreground">{zh ? '管头拉脱力 / 许用 (App.A)' : 'Pull-Out / Allow'}</span><strong>{tsRes.data.joint_load_n} / {tsRes.data.allow_joint_load_n} N</strong></div>
              </div>
            )}
          </CardContent>
        </Card>

        {/* 4. Bolted Flange Waters Gasket & Target Torque */}
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-3">
            <CardTitle className="text-sm font-bold">4. {zh ? '法兰垫片比压、螺栓与扭矩 (ASME App.2 Waters)' : 'Flange Gasket, Bolt & Torque (Waters)'}</CardTitle>
            {flRes.ok && (
              <Badge variant={flRes.data.passed ? 'secondary' : 'destructive'} className={flRes.data.passed ? 'text-emerald-600 dark:text-emerald-400' : ''}>
                {flRes.data.status}
              </Badge>
            )}
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="grid grid-cols-3 gap-2">
              <div className="col-span-3">
                <Label className="text-[11px]">{zh ? '垫片类型 (ASME Table 2-5.1)' : 'Gasket Type'}</Label>
                <select value={flIn.gasket_type} onChange={(e) => setFlIn((p) => ({ ...p, gasket_type: e.target.value }))} className="mt-0.5 flex h-8 w-full rounded-md border border-input bg-background px-2 text-xs">
                  {Object.entries(GASKET_FACTORS).map(([k, v]: [string, any]) => <option key={k} value={k}>{v.label}</option>)}
                </select>
              </div>
              <div><Label className="text-[11px]">P (MPa)</Label><Input type="number" step="0.1" value={flIn.design_pressure_mpa} onChange={(e) => setFlIn((p) => ({ ...p, design_pressure_mpa: Number(e.target.value) }))} className="h-8 text-xs" /></div>
              <div><Label className="text-[11px]">Gasket OD/ID</Label><div className="grid grid-cols-2 gap-1"><Input type="number" value={flIn.gasket_od_mm} onChange={(e) => setFlIn((p) => ({ ...p, gasket_od_mm: Number(e.target.value) }))} className="h-8 px-1 text-xs" /><Input type="number" value={flIn.gasket_id_mm} onChange={(e) => setFlIn((p) => ({ ...p, gasket_id_mm: Number(e.target.value) }))} className="h-8 px-1 text-xs" /></div></div>
              <div><Label className="text-[11px]">Bolts × M</Label><div className="grid grid-cols-2 gap-1"><Input type="number" value={flIn.bolt_count} onChange={(e) => setFlIn((p) => ({ ...p, bolt_count: Number(e.target.value) }))} className="h-8 px-1 text-xs" /><Input type="number" value={flIn.bolt_nom_dia_mm} onChange={(e) => setFlIn((p) => ({ ...p, bolt_nom_dia_mm: Number(e.target.value) }))} className="h-8 px-1 text-xs" /></div></div>
            </div>
            {flRes.ok && (
              <div className="rounded-lg border border-border bg-muted/30 p-3 text-xs tabular space-y-1">
                <div className="flex justify-between"><span className="text-muted-foreground">{zh ? '操作 Wm1 / 预紧 Wm2' : 'Wm1(op) / Wm2(seat)'}</span><strong>{flRes.data.wm1_operating_kn} / {flRes.data.wm2_seating_kn} kN</strong></div>
                <div className="flex justify-between"><span className="text-muted-foreground">{zh ? '螺栓截面积 Am / Ab' : 'Bolt Area Am / Ab'}</span><strong>{flRes.data.am_required_mm2} / {flRes.data.ab_provided_mm2} mm² (×{flRes.data.bolt_area_ratio})</strong></div>
                <div className="flex justify-between"><span className="text-muted-foreground">{zh ? '车间目标拧紧扭矩 (K=0.20)' : 'Workshop Target Torque'}</span><strong className="text-primary">{flRes.data.target_bolt_torque_nm} N·m</strong></div>
              </div>
            )}
          </CardContent>
        </Card>

        {/* 5. Horizontal Twin-Saddle Local Stress (L.P. Zick 1951) */}
        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between pb-3">
            <CardTitle className="text-sm font-bold">5. {zh ? '卧式双鞍座局部应力 Zick 分析 (L.P. Zick 1951 / NB/T 47042 · 120°包角)' : 'Horizontal Twin-Saddle Local Stress (L.P. Zick 1951 / 120°)'}</CardTitle>
            {sadRes.ok && (
              <Badge variant={sadRes.data.passed ? 'secondary' : 'destructive'} className={sadRes.data.passed ? 'text-emerald-600 dark:text-emerald-400' : ''}>
                {sadRes.data.status}
              </Badge>
            )}
          </CardHeader>
          <CardContent className="grid gap-4 lg:grid-cols-12">
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:col-span-6">
              <div><Label className="text-[11px]">Do (mm)</Label><Input type="number" value={sadIn.shell_od_mm} onChange={(e) => setSadIn((p) => ({ ...p, shell_od_mm: Number(e.target.value) }))} className="h-8 text-xs" /></div>
              <div><Label className="text-[11px]">t_nom (mm)</Label><Input type="number" step="0.5" value={sadIn.shell_thickness_mm} onChange={(e) => setSadIn((p) => ({ ...p, shell_thickness_mm: Number(e.target.value) }))} className="h-8 text-xs" /></div>
              <div><Label className="text-[11px]">Tangent L (mm)</Label><Input type="number" value={sadIn.shell_tangent_length_mm} onChange={(e) => setSadIn((p) => ({ ...p, shell_tangent_length_mm: Number(e.target.value) }))} className="h-8 text-xs" /></div>
              <div><Label className="text-[11px]">Offset A (mm)</Label><Input type="number" value={sadIn.saddle_offset_a_mm} onChange={(e) => setSadIn((p) => ({ ...p, saddle_offset_a_mm: Number(e.target.value) }))} className="h-8 text-xs" /></div>
              <div><Label className="text-[11px]">{zh ? '充水总重 (kg)' : 'Flooded Mass (kg)'}</Label><Input type="number" step="200" value={sadIn.flooded_mass_kg} onChange={(e) => setSadIn((p) => ({ ...p, flooded_mass_kg: Number(e.target.value) }))} className="h-8 text-xs" /></div>
              <div><Label className="text-[11px]">{zh ? '鞍座宽 b (mm)' : 'Saddle Width'}</Label><Input type="number" value={sadIn.saddle_width_mm} onChange={(e) => setSadIn((p) => ({ ...p, saddle_width_mm: Number(e.target.value) }))} className="h-8 text-xs" /></div>
            </div>
            {sadRes.ok && (
              <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 lg:col-span-6">
                <div className="rounded-lg border border-border bg-muted/30 p-2.5">
                  <div className="text-[10px] text-muted-foreground">{zh ? '单鞍座反力 Q' : 'Reaction Q'}</div>
                  <div className="tabular text-base font-bold">{sadRes.data.saddle_reaction_kn} kN</div>
                </div>
                <div className="rounded-lg border border-border bg-muted/30 p-2.5">
                  <div className="text-[10px] text-muted-foreground">{zh ? '跨中/鞍座 σ1/σ2' : 'σ1 / σ2'}</div>
                  <div className="tabular text-base font-bold">{sadRes.data.sigma1_midspan_mpa} / {sadRes.data.sigma2_saddle_mpa}</div>
                </div>
                <div className="rounded-lg border border-border bg-muted/30 p-2.5">
                  <div className="text-[10px] text-muted-foreground">{zh ? '筒体切应力 τ' : 'Shear τ'}</div>
                  <div className="tabular text-base font-bold">{sadRes.data.tau_shear_mpa} MPa</div>
                </div>
                <div className="rounded-lg border border-border bg-muted/30 p-2.5">
                  <div className="text-[10px] text-muted-foreground">{zh ? '尖角应力 σ4 / 1.25S' : 'Horn σ4 / 1.25S'}</div>
                  <div className={`tabular text-base font-bold ${sadRes.data.wear_plate_recommended ? 'text-destructive' : 'text-emerald-500'}`}>
                    {sadRes.data.sigma4_horn_mpa} / {sadRes.data.allowable_horn_mpa}
                  </div>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
