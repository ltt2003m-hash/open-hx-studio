import React, { useMemo, useState } from 'react'
import {
  Activity,
  AlertTriangle,
  Download,
  FlaskConical,
  Play,
  ShieldAlert,
  Upload,
} from 'lucide-react'
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ReferenceArea,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { toast } from 'sonner'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import {
  SHOP_5ALLOY_KEYS,
  analyzeOperatingEnvelope,
  calcShellsideBellDelaware,
  calcThinWallPrecheck,
  calcTubeVibrationTema,
  compareExperimentalData,
  exportExperimentalComparisonCsv,
  exportExperimentalComparisonJson,
  exportSweepCsv,
  parseCalibrationCsv,
  sweepParameter,
} from '@/lib/kernel'
import { downloadTextFile } from '@/lib/download'

export const CALIBRATOR_PRESETS: Record<string, string> = {
  coil_5col: `case_id,airflow_m3_h,t_air_in_c,measured_duty_kw,measured_air_dp_pa
EXP-01,10000,20,132.0,42.0
EXP-02,15000,20,174.0,88.0
EXP-03,18000,25,190.0,124.0
EXP-04,22000,30,208.0,180.0`,
  coil_11col_fouled: `case_id,equipment_type,primary_flow_m3_h,secondary_flow_m3_h,t_hot_in_c,t_hot_out_c,t_cold_in_c,t_cold_out_c,measured_duty_kw,measured_dp_kpa,measured_mass_kg
COIL-FOUL-01,coil,18.0,15000,85.0,80.95,20.0,36.3,82.5,0.145,145.5
COIL-THIN-02,coil,18.0,15000,85.0,81.26,20.0,35.1,76.0,0.118,128.0`,
  ael_specimen: `case_id,equipment_type,primary_flow_m3_h,secondary_flow_m3_h,t_hot_in_c,t_hot_out_c,t_cold_in_c,t_cold_out_c,measured_duty_kw,measured_dp_kpa,measured_mass_kg,theoretical_mass_kg
SPECIMEN-AEL800,ael,48.0,65.0,95.0,71.0,28.0,45.2,1294.0,24.5,2845.0,2860.0`,
  preheater_nd: `case_id,equipment_type,primary_flow_m3_h,secondary_flow_m3_h,t_hot_in_c,t_hot_out_c,t_cold_in_c,t_cold_out_c,measured_duty_kw,measured_dp_kpa,measured_mass_kg,theoretical_mass_kg
PRE-ND-01,preheater,26000,14500,260.0,158.0,25.0,131.5,510.0,1.85,1820.0,1800.0`,
}

interface RnDPanelProps {
  mode: 'rnd' | 'calibrator'
  lang: 'en' | 'zh'
  activeCoilSpec: Record<string, any>
  theoreticalMassKg?: number
  strict5AlloyMode: boolean
}

export function RnDCalibratorPanel({
  mode,
  lang,
  activeCoilSpec,
  theoreticalMassKg,
  strict5AlloyMode,
}: RnDPanelProps) {
  const zh = lang === 'zh'

  // Bell-Delaware state
  const [bd, setBd] = useState({
    di_mm: 539.75,
    tube_od_mm: 25.4,
    tube_pitch_mm: 31.75,
    layout_angle_deg: 90,
    baffle_spacing_mm: 127,
    baffle_cut_pct: 25,
    n_baffles: 37,
    sealing_strip_pairs: 2,
    mass_flow_kg_s: 5.5187,
    rho_kg_m3: 730,
    cp_kj_kg_k: 2.47,
    mu_pa_s: 0.000401,
    k_w_mk: 0.132,
  })

  // TEMA FIV state
  const [vib, setVib] = useState({
    tube_od_mm: 19.05,
    tube_wall_mm: 1.65,
    tube_pitch_mm: 25.4,
    unsupported_span_mm: 1100,
    crossflow_velocity_m_s: 1.2,
    shell_fluid_rho_kg_m3: 990,
    tube_material: '304',
    support_condition: 'fixed_pinned',
    eval_baffle_window: true,
  })

  // Thin-Wall Precheck state
  const [pw, setPw] = useState({
    standard: 'ASME_VIII_DIV1',
    material: '304',
    design_pressure_mpa: 0.08,
    design_temp_c: 150,
    shell_id_mm: 800,
    shell_thickness_mm: 8,
    head_type: 'ellipsoidal_2_1',
    weld_joint_efficiency: 0.85,
    corrosion_allowance_mm: 1.5,
    equipment_type: 'shell_and_tube',
    gas_dp_kpa: 12,
  })

  // Sensitivity sweep state
  const [swParam, setSwParam] = useState('airflow_m3_h')
  const [swMin, setSwMin] = useState(6000)
  const [swMax, setSwMax] = useState(28000)
  const [swSteps, setSwSteps] = useState(9)

  // Calibrator state
  const [presetKey, setPresetKey] = useState('coil_11col_fouled')
  const [csvText, setCsvText] = useState(CALIBRATOR_PRESETS.coil_11col_fouled)

  const bdRes = useMemo(() => {
    try {
      return { ok: true, data: calcShellsideBellDelaware(bd) }
    } catch (e: any) {
      return { ok: false, error: e.message }
    }
  }, [bd])

  const vibRes = useMemo(() => {
    try {
      return { ok: true, data: calcTubeVibrationTema({ ...vib, strict_5alloy_mode: strict5AlloyMode }) }
    } catch (e: any) {
      return { ok: false, error: e.message }
    }
  }, [vib, strict5AlloyMode])

  const pwRes = useMemo(() => {
    try {
      return { ok: true, data: calcThinWallPrecheck({ ...pw, strict_5alloy_mode: strict5AlloyMode }) }
    } catch (e: any) {
      return { ok: false, error: e.message }
    }
  }, [pw, strict5AlloyMode])

  const sweepRes = useMemo(() => {
    try {
      const steps = Math.max(3, Math.min(25, swSteps))
      const vals = Array.from({ length: steps }, (_, i) => swMin + ((swMax - swMin) * i) / (steps - 1))
      return { ok: true, data: sweepParameter(activeCoilSpec, swParam, vals, strict5AlloyMode) }
    } catch (e: any) {
      return { ok: false, error: e.message }
    }
  }, [activeCoilSpec, swParam, swMin, swMax, swSteps, strict5AlloyMode])

  const envelopeRes = useMemo(() => {
    try {
      const afBase = Number(activeCoilSpec.airflow_m3_h || 15000)
      const afGrid = [0.6, 0.85, 1.0, 1.25].map((k) => Math.round(afBase * k))
      return analyzeOperatingEnvelope(activeCoilSpec, afGrid, [10, 20, 30, 40])
    } catch {
      return null
    }
  }, [activeCoilSpec])

  const calRes = useMemo(() => {
    try {
      const recs = parseCalibrationCsv(csvText)
      const spec = { ...activeCoilSpec, theoretical_mass_kg: theoreticalMassKg }
      return { ok: true, data: compareExperimentalData(spec, recs, strict5AlloyMode) }
    } catch (e: any) {
      return { ok: false, error: e.message }
    }
  }, [csvText, activeCoilSpec, theoreticalMassKg, strict5AlloyMode])

  if (mode === 'calibrator') {
    const comp = calRes.ok ? calRes.data : null
    const rfStatus = comp?.fouling_status || 'CLEAN'
    const wbStatus = comp?.weighbridge_alert || 'NOT_PROVIDED'
    const chartData = (comp?.rows || []).map((r: any) => ({
      name: r.case_id,
      [zh ? '实测负荷 (kW)' : 'Measured (kW)']: r.measured_duty_kw,
      [zh ? '内核预测 (kW)' : 'Predicted (kW)']: r.predicted_duty_kw,
    }))

    return (
      <div className="space-y-6">
        <Card id="calibratorPanel">
          <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2 pb-4">
            <div>
              <CardTitle className="flex items-center gap-2 text-lg">
                <FlaskConical className="h-5 w-5 text-primary" />
                {zh ? '车间与台架实测盲测校准器（污垢热阻 Rf 反算 + ±3% 地磅验收）' : 'Workshop & Test-Bench Calibrator (Rf Back-Calc & ±3% Weighbridge)'}
              </CardTitle>
              <CardDescription>
                {zh
                  ? '支持 5 列盘管风洞 CSV 或 11 列完整冷热双流股 CSV；强制热力学第一定律（热平衡偏差 ≤2%）与第二定律拦截。'
                  : 'Supports 5-col coil bench or 11-col two-stream field CSV with strict 1st-Law (<=2% balance) & 2nd-Law gates.'}
              </CardDescription>
            </div>
            <div className="flex flex-wrap gap-2">
              <Badge
                id="calibratorRfBadge"
                variant={rfStatus === 'CLEAN' ? 'secondary' : 'destructive'}
                className="tabular text-xs"
              >
                {comp?.rf_backcalc_m2k_w != null ? `Rf ${comp.rf_backcalc_m2k_w} m²K/W · ${rfStatus}` : rfStatus}
              </Badge>
              <Badge
                id="calibratorMassBadge"
                variant={wbStatus === 'PASS' || wbStatus === 'NOT_PROVIDED' ? 'secondary' : 'destructive'}
                className="tabular text-xs"
              >
                {comp?.delta_mass_pct != null
                  ? `${wbStatus} (${comp.delta_mass_pct >= 0 ? '+' : ''}${comp.delta_mass_pct}%)`
                  : `Weighbridge: ${wbStatus}`}
              </Badge>
            </div>
          </CardHeader>
          <CardContent className="grid gap-6 lg:grid-cols-12">
            <div className="space-y-3 lg:col-span-5">
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <Label className="text-xs">{zh ? '权威内置实测数据集' : 'Built-In Authoritative Preset'}</Label>
                  <select
                    id="expPresetSelect"
                    value={presetKey}
                    onChange={(e) => {
                      const k = e.target.value
                      setPresetKey(k)
                      if (CALIBRATOR_PRESETS[k]) setCsvText(CALIBRATOR_PRESETS[k])
                    }}
                    className="mt-1 flex h-9 w-full rounded-md border border-input bg-background px-2.5 text-xs text-foreground"
                  >
                    <option value="coil_5col">5-Col Coil Bench (Airflow Sweep)</option>
                    <option value="coil_11col_fouled">11-Col Field Coil (Rf Fouling + Weighbridge Alert)</option>
                    <option value="ael_specimen">11-Col SPECIMEN-AEL800 (Shell & Tube)</option>
                    <option value="preheater_nd">11-Col ND Steel Preheater (&lt;100 kPa)</option>
                  </select>
                </div>
                <div>
                  <Label className="text-xs">{zh ? '上传本地 CSV 文件' : 'Upload Local .CSV'}</Label>
                  <label className="mt-1 flex h-9 cursor-pointer items-center justify-center gap-1.5 rounded-md border border-dashed border-input bg-muted/30 px-3 text-xs font-medium hover:bg-accent">
                    <Upload className="h-3.5 w-3.5" />
                    {zh ? '选择 CSV...' : 'Choose CSV...'}
                    <input
                      id="expCsvFile"
                      type="file"
                      accept=".csv,text/csv"
                      className="hidden"
                      onChange={(e) => {
                        const f = e.target.files?.[0]
                        if (!f) return
                        const rd = new FileReader()
                        rd.onload = () => setCsvText(String(rd.result || ''))
                        rd.readAsText(f)
                      }}
                    />
                  </label>
                </div>
              </div>

              <div>
                <Label className="text-xs">{zh ? '实测台架 CSV 数据' : 'Experimental / Field CSV'}</Label>
                <Textarea
                  id="expCsvInput"
                  rows={6}
                  value={csvText}
                  onChange={(e) => setCsvText(e.target.value)}
                  className="mt-1 font-mono text-xs"
                />
              </div>

              <div className="flex flex-wrap gap-2">
                <Button
                  id="btnLoadExpPreset"
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    if (CALIBRATOR_PRESETS[presetKey]) {
                      setCsvText(CALIBRATOR_PRESETS[presetKey])
                      toast.success(zh ? '已载入权威实测样本并完成实时校准' : 'Loaded authoritative preset CSV')
                    }
                  }}
                >
                  {zh ? '载入预设' : 'Load Preset'}
                </Button>
                <Button
                  id="btnExportExpCsv"
                  size="sm"
                  variant="secondary"
                  disabled={!comp}
                  onClick={() => comp && downloadTextFile('open-hx-calibration.csv', exportExperimentalComparisonCsv(comp), 'text/csv', lang)}
                >
                  <Download className="mr-1.5 h-3.5 w-3.5" />
                  .CSV
                </Button>
                <Button
                  id="btnExportExpJson"
                  size="sm"
                  variant="secondary"
                  disabled={!comp}
                  onClick={() => comp && downloadTextFile('open-hx-calibration.json', exportExperimentalComparisonJson(comp), 'application/json', lang)}
                >
                  <Download className="mr-1.5 h-3.5 w-3.5" />
                  .JSON
                </Button>
              </div>

              {!calRes.ok && (
                <Alert variant="destructive">
                  <AlertTriangle className="h-4 w-4" />
                  <AlertTitle>{zh ? '物理守恒/输入拦截' : 'Physics Guardrail Blocked'}</AlertTitle>
                  <AlertDescription className="text-xs">{calRes.error}</AlertDescription>
                </Alert>
              )}
            </div>

            <div className="space-y-4 lg:col-span-7">
              {comp && (
                <>
                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                    <div className="rounded-lg border border-border bg-muted/30 p-3">
                      <div className="text-[11px] text-muted-foreground">Duty MAE</div>
                      <div className="tabular text-lg font-bold">{comp.duty_mae_kw} kW</div>
                    </div>
                    <div className="rounded-lg border border-border bg-muted/30 p-3">
                      <div className="text-[11px] text-muted-foreground">Duty RMSE</div>
                      <div className="tabular text-lg font-bold">{comp.duty_rmse_kw} kW</div>
                    </div>
                    <div className="rounded-lg border border-border bg-muted/30 p-3">
                      <div className="text-[11px] text-muted-foreground">MAPE / Max</div>
                      <div className="tabular text-lg font-bold">{comp.duty_mape_pct}%</div>
                    </div>
                    <div className="rounded-lg border border-border bg-muted/30 p-3">
                      <div className="text-[11px] text-muted-foreground">Back-Calc Rf</div>
                      <div className="tabular text-lg font-bold text-primary">{comp.rf_backcalc_m2k_w ?? '--'}</div>
                    </div>
                  </div>

                  <div className="h-[200px] w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={chartData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                        <XAxis dataKey="name" tick={{ fontSize: 11, fill: 'var(--muted-foreground)' }} />
                        <YAxis tick={{ fontSize: 11, fill: 'var(--muted-foreground)' }} unit="kW" />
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
                        <Bar isAnimationActive={false} dataKey={zh ? '实测负荷 (kW)' : 'Measured (kW)'} fill="var(--chart-1)" radius={[4, 4, 0, 0]} />
                        <Bar isAnimationActive={false} dataKey={zh ? '内核预测 (kW)' : 'Predicted (kW)'} fill="var(--chart-2)" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>

                  <div className="rounded-lg border border-border overflow-x-auto">
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>Case</TableHead>
                          <TableHead className="text-right">Meas (kW)</TableHead>
                          <TableHead className="text-right">Pred (kW)</TableHead>
                          <TableHead className="text-right">Rel%</TableHead>
                          <TableHead>Rf (m²K/W)</TableHead>
                          <TableHead>Weighbridge</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody id="expRowsBody">
                        {comp.rows.map((r: any) => (
                          <TableRow key={r.case_id}>
                            <TableCell className="font-mono text-xs font-semibold">{r.case_id}</TableCell>
                            <TableCell className="tabular text-right text-xs">{r.measured_duty_kw}</TableCell>
                            <TableCell className="tabular text-right text-xs">{r.predicted_duty_kw}</TableCell>
                            <TableCell className="tabular text-right text-xs">{r.rel_err_pct}%</TableCell>
                            <TableCell className="tabular text-xs">
                              {r.rf_backcalc_m2k_w ?? '-'} ({r.fouling_status || '-'})
                            </TableCell>
                            <TableCell className="text-xs">
                              <Badge
                                variant={
                                  r.weighbridge_alert === 'PASS' || r.weighbridge_alert === 'NOT_PROVIDED'
                                    ? 'secondary'
                                    : 'destructive'
                                }
                                className="text-[11px]"
                              >
                                {r.weighbridge_alert || '-'}
                                {r.delta_mass_pct != null ? ` (${r.delta_mass_pct}%)` : ''}
                              </Badge>
                            </TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </div>
                </>
              )}
            </div>
          </CardContent>
        </Card>
      </div>
    )
  }

  // R&D Physics Sweep, Bell-Delaware, TEMA FIV & ASME/GB Thin-Wall
  const sweepPoints = (sweepRes.ok ? sweepRes.data?.points : []) || []
  const infeasibleXs = sweepPoints.filter((p: any) => !p.feasible).map((p: any) => p.value)
  const infMin = infeasibleXs.length ? Math.min(...infeasibleXs) : null
  const infMax = infeasibleXs.length ? Math.max(...infeasibleXs) : null

  return (
    <div className="space-y-6">
      {/* Parameter Sensitivity Sweep (Recharts ComposedChart) */}
      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2 pb-3">
          <div>
            <CardTitle className="flex items-center gap-2 text-lg">
              <Activity className="h-5 w-5 text-primary" />
              {zh ? '多参数物理敏感性扫描与二维工况包络矩阵' : 'Parameter Sensitivity Sweep & 2D Operating Envelope'}
            </CardTitle>
            <CardDescription>
              {zh ? '红色阴影区自动标注风速飞溅 / 压降 / 振动越界的物理不可行域，支持一键导出 CSV。' : 'Shaded red bands mark physically infeasible operating bounds (carryover, dP, vibration).'}
            </CardDescription>
          </div>
          <Button
            size="sm"
            variant="outline"
            disabled={!sweepRes.ok}
            onClick={() => sweepRes.ok && downloadTextFile('open-hx-sweep.csv', exportSweepCsv(sweepRes.data), 'text/csv', lang)}
          >
            <Download className="mr-1.5 h-3.5 w-3.5" />
            {zh ? '导出扫描 .CSV' : 'Export Sweep .CSV'}
          </Button>
        </CardHeader>
        <CardContent className="space-y-5">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div>
              <Label className="text-xs">{zh ? '扫描自变量' : 'Sweep Variable'}</Label>
              <select
                value={swParam}
                onChange={(e) => setSwParam(e.target.value)}
                className="mt-1 flex h-9 w-full rounded-md border border-input bg-background px-2.5 text-xs text-foreground"
              >
                <option value="airflow_m3_h">Airflow (m³/h)</option>
                <option value="fin_pitch_mm">Fin Pitch (mm)</option>
                <option value="t_air_in_c">Inlet Air Temp (°C)</option>
              </select>
            </div>
            <div>
              <Label className="text-xs">{zh ? '起始值 Min' : 'Min Value'}</Label>
              <Input type="number" value={swMin} onChange={(e) => setSwMin(Number(e.target.value))} className="mt-1" />
            </div>
            <div>
              <Label className="text-xs">{zh ? '终止值 Max' : 'Max Value'}</Label>
              <Input type="number" value={swMax} onChange={(e) => setSwMax(Number(e.target.value))} className="mt-1" />
            </div>
            <div>
              <Label className="text-xs">{zh ? '采样点数' : 'Steps'}</Label>
              <Input type="number" min={3} max={25} value={swSteps} onChange={(e) => setSwSteps(Number(e.target.value))} className="mt-1" />
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-12">
            <div id="sweepSvgBox" className="h-[290px] w-full rounded-xl border border-border bg-muted/20 p-3 lg:col-span-7">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={sweepPoints} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
                  <defs>
                    <linearGradient id="dutyGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="var(--chart-1)" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="var(--chart-1)" stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="value" tick={{ fontSize: 11, fill: 'var(--muted-foreground)' }} />
                  <YAxis yAxisId="left" tick={{ fontSize: 11, fill: 'var(--chart-1)' }} unit="kW" />
                  <YAxis yAxisId="right" orientation="right" tick={{ fontSize: 11, fill: 'var(--chart-3)' }} unit="Pa" />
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
                  {infMin != null && infMax != null && (
                    <ReferenceArea yAxisId="left" x1={infMin} x2={infMax} fill="#ef4444" fillOpacity={0.14} />
                  )}
                  <Area
                    yAxisId="left"
                    type="monotone"
                    isAnimationActive={false}
                    dataKey="total_duty_kw"
                    name={zh ? '换热量 (kW)' : 'Duty (kW)'}
                    stroke="var(--chart-1)"
                    strokeWidth={2.5}
                    fill="url(#dutyGrad)"
                  />
                  <Line
                    yAxisId="right"
                    type="monotone"
                    isAnimationActive={false}
                    dataKey="air_pressure_drop_pa"
                    name={zh ? '风阻 ΔP (Pa)' : 'Air ΔP (Pa)'}
                    stroke="var(--chart-3)"
                    strokeWidth={2}
                    strokeDasharray="5 3"
                    dot={{ r: 3 }}
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </div>

            <div className="rounded-xl border border-border overflow-x-auto lg:col-span-5">
              <div className="border-b border-border bg-muted/30 px-3 py-2 text-xs font-semibold">
                {zh ? '二维工况可行域包络（风量 × 进风温度）' : '2D Operating Envelope (Airflow × Tin)'}
              </div>
              {envelopeRes && (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead className="text-xs">m³/h \ °C</TableHead>
                      {[10, 20, 30, 40].map((tt) => (
                        <TableHead key={tt} className="text-right text-xs">
                          {tt}°C
                        </TableHead>
                      ))}
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {envelopeRes.matrix.map((row: any[], ri: number) => (
                      <TableRow key={ri}>
                        <TableCell className="tabular font-mono text-xs font-semibold">{row[0].airflow_m3_h}</TableCell>
                        {row.map((cell: any, ci: number) => (
                          <TableCell
                            key={ci}
                            className={`tabular text-right text-xs font-semibold ${
                              cell.feasible ? 'text-emerald-600 dark:text-emerald-400' : 'text-destructive'
                            }`}
                            title={cell.limiting_constraint || 'FEASIBLE'}
                          >
                            {cell.total_duty_kw != null ? `${cell.total_duty_kw.toFixed(1)}kW${cell.feasible ? '' : ' !'}` : 'ERR'}
                          </TableCell>
                        ))}
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Bell-Delaware, TEMA FIV & ASME/GB150 Thin-Wall Cards */}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-bold">1. Bell-Delaware {zh ? '壳程传热与压降' : 'Shell-Side'}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="grid grid-cols-2 gap-2">
              <div>
                <Label className="text-[11px]">Di (mm)</Label>
                <Input type="number" value={bd.di_mm} onChange={(e) => setBd((p) => ({ ...p, di_mm: Number(e.target.value) }))} className="h-8 text-xs" />
              </div>
              <div>
                <Label className="text-[11px]">Baffle Lbc (mm)</Label>
                <Input type="number" value={bd.baffle_spacing_mm} onChange={(e) => setBd((p) => ({ ...p, baffle_spacing_mm: Number(e.target.value) }))} className="h-8 text-xs" />
              </div>
              <div>
                <Label className="text-[11px]">Mass Flow (kg/s)</Label>
                <Input type="number" step="0.5" value={bd.mass_flow_kg_s} onChange={(e) => setBd((p) => ({ ...p, mass_flow_kg_s: Number(e.target.value) }))} className="h-8 text-xs" />
              </div>
              <div>
                <Label className="text-[11px]">Baffle Cut (%)</Label>
                <Input type="number" value={bd.baffle_cut_pct} onChange={(e) => setBd((p) => ({ ...p, baffle_cut_pct: Number(e.target.value) }))} className="h-8 text-xs" />
              </div>
            </div>
            {bdRes.ok ? (
              <div className="space-y-1.5 rounded-lg border border-border bg-muted/30 p-3 text-xs tabular">
                <div className="flex justify-between"><span className="text-muted-foreground">Shell Re_s / Pr_s</span><strong>{bdRes.data.reynolds_shell} / {bdRes.data.prandtl_shell}</strong></div>
                <div className="flex justify-between"><span className="text-muted-foreground">J (c·l·b·s·r)</span><strong>{bdRes.data.j_c}·{bdRes.data.j_l}·{bdRes.data.j_b}·{bdRes.data.j_s}·{bdRes.data.j_r}</strong></div>
                <div className="flex justify-between"><span className="text-muted-foreground">Shell HTC h_s</span><strong className="text-primary">{bdRes.data.shell_htc_w_m2k} W/m²K</strong></div>
                <div className="flex justify-between"><span className="text-muted-foreground">Shell ΔP</span><strong>{bdRes.data.shell_pressure_drop_kpa} kPa</strong></div>
              </div>
            ) : (
              <Alert variant="destructive"><AlertDescription className="text-xs">{bdRes.error}</AlertDescription></Alert>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-bold">2. TEMA / Connors {zh ? '流致振动' : 'Tube FIV'}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="grid grid-cols-2 gap-2">
              <div>
                <Label className="text-[11px]">Span (mm)</Label>
                <Input type="number" value={vib.unsupported_span_mm} onChange={(e) => setVib((p) => ({ ...p, unsupported_span_mm: Number(e.target.value) }))} className="h-8 text-xs" />
              </div>
              <div>
                <Label className="text-[11px]">Crossflow V (m/s)</Label>
                <Input type="number" step="0.1" value={vib.crossflow_velocity_m_s} onChange={(e) => setVib((p) => ({ ...p, crossflow_velocity_m_s: Number(e.target.value) }))} className="h-8 text-xs" />
              </div>
              <div>
                <Label className="text-[11px]">Tube OD (mm)</Label>
                <Input type="number" value={vib.tube_od_mm} onChange={(e) => setVib((p) => ({ ...p, tube_od_mm: Number(e.target.value) }))} className="h-8 text-xs" />
              </div>
              <div>
                <Label className="text-[11px]">Alloy</Label>
                <select value={vib.tube_material} onChange={(e) => setVib((p) => ({ ...p, tube_material: e.target.value }))} className="flex h-8 w-full rounded-md border border-input bg-background px-2 text-xs">
                  {SHOP_5ALLOY_KEYS.map((k: string) => <option key={k} value={k}>{k}</option>)}
                </select>
              </div>
            </div>
            {vibRes.ok ? (
              <div className="space-y-1.5 rounded-lg border border-border bg-muted/30 p-3 text-xs tabular">
                <div className="flex justify-between"><span className="text-muted-foreground">Natural Freq f_n</span><strong>{vibRes.data.natural_frequency_hz} Hz</strong></div>
                <div className="flex justify-between"><span className="text-muted-foreground">Connors V_crit</span><strong>{vibRes.data.critical_velocity_m_s} m/s</strong></div>
                <div className="flex justify-between"><span className="text-muted-foreground">Ratio R_FE</span><strong className={vibRes.data.stability_status === 'PASS' ? 'text-emerald-500' : 'text-destructive'}>{vibRes.data.stability_ratio_rfe} ({vibRes.data.stability_status})</strong></div>
                <div className="flex justify-between"><span className="text-muted-foreground">Vortex f_vs / f_n</span><strong>{vibRes.data.vortex_freq_ratio}</strong></div>
              </div>
            ) : (
              <Alert variant="destructive"><AlertDescription className="text-xs">{vibRes.error}</AlertDescription></Alert>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-bold">3. ASME VIII-1 / GB 150 {zh ? '薄壁预校核' : 'Thin-Wall Pre-Check'}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="grid grid-cols-2 gap-2">
              <div>
                <Label className="text-[11px]">Code</Label>
                <select value={pw.standard} onChange={(e) => setPw((p) => ({ ...p, standard: e.target.value }))} className="flex h-8 w-full rounded-md border border-input bg-background px-2 text-xs">
                  <option value="ASME_VIII_DIV1">ASME VIII-1</option>
                  <option value="GB_T_150">GB/T 150</option>
                </select>
              </div>
              <div>
                <Label className="text-[11px]">P (MPa)</Label>
                <Input type="number" step="0.01" value={pw.design_pressure_mpa} onChange={(e) => setPw((p) => ({ ...p, design_pressure_mpa: Number(e.target.value) }))} className="h-8 text-xs" />
              </div>
              <div>
                <Label className="text-[11px]">Shell ID (mm)</Label>
                <Input type="number" value={pw.shell_id_mm} onChange={(e) => setPw((p) => ({ ...p, shell_id_mm: Number(e.target.value) }))} className="h-8 text-xs" />
              </div>
              <div>
                <Label className="text-[11px]">Thickness (mm)</Label>
                <Input type="number" value={pw.shell_thickness_mm} onChange={(e) => setPw((p) => ({ ...p, shell_thickness_mm: Number(e.target.value) }))} className="h-8 text-xs" />
              </div>
            </div>
            {pwRes.ok ? (
              <div className="space-y-1.5 rounded-lg border border-border bg-muted/30 p-3 text-xs tabular">
                <div className="flex justify-between"><span className="text-muted-foreground">Allowable S(T)</span><strong>{pwRes.data.allowable_stress_mpa} MPa</strong></div>
                <div className="flex justify-between"><span className="text-muted-foreground">t_req / MAWP</span><strong className="text-primary">{pwRes.data.t_shell_req_mm} mm / {pwRes.data.mawp_shell_mpa} MPa</strong></div>
                <div className="flex justify-between"><span className="text-muted-foreground">Shell / Head</span><strong>{pwRes.data.shell_pass ? 'PASS' : 'FAIL'} / {pwRes.data.head_pass ? 'PASS' : 'FAIL'}</strong></div>
              </div>
            ) : (
              <Alert variant="destructive"><AlertDescription className="text-xs">{pwRes.error}</AlertDescription></Alert>
            )}
            <div className="flex items-start gap-2 rounded-md border border-amber-500/30 bg-amber-500/10 p-2 text-[11px] text-amber-600 dark:text-amber-300">
              <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              <span>
                {zh
                  ? '工程预估仅供参考，严禁替代法定压力容器设计签章（ASME Sec VIII / GB/T 150 / TSG 21）。'
                  : 'ENGINEERING PRE-ESTIMATE ONLY — DOES NOT REPLACE STATUTORY PRESSURE VESSEL DESIGN STAMP.'}
              </span>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
