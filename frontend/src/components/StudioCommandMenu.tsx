import React, { useEffect } from 'react'
import {
  Box,
  Calculator,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  FlaskConical,
  Gauge,
  Moon,
  Palette,
  Scale,
  Sun,
  Wrench,
} from 'lucide-react'
import {
  CommandDialog,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
  CommandSeparator,
} from '@/components/ui/command'
import { useTheme, type AccentSkin } from '@/context/theme-provider'

export type StudioTabId =
  | 'studio'
  | 'selector'
  | 'mechanical'
  | 'flange-weight'
  | 'rnd'
  | 'calibrator'
  | 'workshop'
  | 'benchmarks'
  | 'showcase-rfq'

interface StudioCommandMenuProps {
  open: boolean
  onOpenChange: (v: boolean) => void
  lang: 'en' | 'zh'
  onNavigate: (tab: StudioTabId) => void
  onApplyPreset: (preset: string) => void
  onExportStep: () => void
  onExportDxf: () => void
  onExportStl: () => void
  onToggleLang: () => void
  onToggleUnit: () => void
}

export function StudioCommandMenu({
  open,
  onOpenChange,
  lang,
  onNavigate,
  onApplyPreset,
  onExportStep,
  onExportDxf,
  onExportStl,
  onToggleLang,
  onToggleUnit,
}: StudioCommandMenuProps) {
  const { theme, setTheme, setAccent } = useTheme()
  const zh = lang === 'zh'

  useEffect(() => {
    const down = (e: KeyboardEvent) => {
      if (e.key === 'k' && (e.metaKey || e.ctrlKey)) {
        e.preventDefault()
        onOpenChange(!open)
      }
    }
    document.addEventListener('keydown', down)
    return () => document.removeEventListener('keydown', down)
  }, [open, onOpenChange])

  const run = (fn: () => void) => {
    onOpenChange(false)
    fn()
  }

  return (
    <CommandDialog open={open} onOpenChange={onOpenChange}>
      <CommandInput placeholder={zh ? '搜索工作区、预设场景、导出格式或主题 (Ctrl+K)...' : 'Search workspaces, scenarios, CAD exports, or themes...'} />
      <CommandList>
        <CommandEmpty>{zh ? '未找到匹配命令' : 'No matching command found.'}</CommandEmpty>

        <CommandGroup heading={zh ? '工程工作区' : 'Workspaces'}>
          <CommandItem onSelect={() => run(() => onNavigate('studio'))}>
            <Box className="mr-2 h-4 w-4" />
            <span>{zh ? '3D CAD 工作室与热工选型' : '3D CAD Studio & Thermal Sizing'}</span>
          </CommandItem>
          <CommandItem onSelect={() => run(() => onNavigate('flange-weight'))}>
            <Scale className="mr-2 h-4 w-4" />
            <span>{zh ? '五国法兰卡尺防撞栓 & 过磅审重' : '5-Std Flanges, Weight Audit & Corrosion'}</span>
          </CommandItem>
          <CommandItem onSelect={() => run(() => onNavigate('rnd'))}>
            <Calculator className="mr-2 h-4 w-4" />
            <span>{zh ? '研发物理扫描 (Bell-Delaware / TEMA / ASME)' : 'R&D Physics Sweep (Bell-Delaware / TEMA / ASME)'}</span>
          </CommandItem>
          <CommandItem onSelect={() => run(() => onNavigate('calibrator'))}>
            <FlaskConical className="mr-2 h-4 w-4" />
            <span>{zh ? '车间台架实测校准器 (Rf & ±3% 地磅)' : 'Workshop Bench Calibrator (Rf & ±3% Weighbridge)'}</span>
          </CommandItem>
          <CommandItem onSelect={() => run(() => onNavigate('workshop'))}>
            <Wrench className="mr-2 h-4 w-4" />
            <span>{zh ? '车间 CAM 工艺包 (STEP / 6m排料 / 跳焊 / CNC)' : 'Workshop CAM Pack (STEP / Nesting / Skip-Weld / CNC)'}</span>
          </CommandItem>
          <CommandItem onSelect={() => run(() => onNavigate('benchmarks'))}>
            <CheckCircle2 className="mr-2 h-4 w-4" />
            <span>{zh ? '17/17 权威物理基准 & 真 OCCT 8.0.1 实测' : '17/17 Authoritative Benchmarks & OCCT 8.0.1'}</span>
          </CommandItem>
          <CommandItem onSelect={() => run(() => onNavigate('showcase-rfq'))}>
            <FileSpreadsheet className="mr-2 h-4 w-4" />
            <span>{zh ? '4K 剖视图谱与技术询价单 (RFQ)' : '4K Cutaway Plates & Custom RFQ Handoff'}</span>
          </CommandItem>
        </CommandGroup>

        <CommandSeparator />

        <CommandGroup heading={zh ? '一键工业预设' : 'Quick Scenarios'}>
          <CommandItem onSelect={() => run(() => { onApplyPreset('steam_dryer'); onNavigate('studio') })}>
            <Gauge className="mr-2 h-4 w-4" />
            <span>{zh ? '蒸汽烘干加热盘管 (304 / 304)' : 'Industrial Dryer Steam Heater (304 / 304)'}</span>
          </CommandItem>
          <CommandItem onSelect={() => run(() => { onApplyPreset('ahu_cooling'); onNavigate('studio') })}>
            <Gauge className="mr-2 h-4 w-4" />
            <span>{zh ? '商用空调湿工况紫铜表冷器 (Copper / Copper)' : 'Commercial AHU Wet Cooling Coil (Copper / Copper)'}</span>
          </CommandItem>
          <CommandItem onSelect={() => run(() => { onApplyPreset('nd_preheater'); onNavigate('studio') })}>
            <Gauge className="mr-2 h-4 w-4" />
            <span>{zh ? '窑炉 ND 钢烟气空预器 (09CrCuSb, <0.1 MPa)' : 'Kiln ND Steel Flue Preheater (09CrCuSb, <0.1 MPa)'}</span>
          </CommandItem>
        </CommandGroup>

        <CommandSeparator />

        <CommandGroup heading={zh ? '一键 CAD 导出' : 'Instant CAD Exports'}>
          <CommandItem onSelect={() => run(onExportStep)}>
            <Download className="mr-2 h-4 w-4" />
            <span>{zh ? '导出生产级多实体 3D .STEP (AP214)' : 'Download Multi-Solid 3D .STEP (AP214)'}</span>
          </CommandItem>
          <CommandItem onSelect={() => run(onExportDxf)}>
            <Download className="mr-2 h-4 w-4" />
            <span>{zh ? '导出 AC1009 R12 .DXF 工程图' : 'Download AC1009 R12 .DXF Drawing'}</span>
          </CommandItem>
          <CommandItem onSelect={() => run(onExportStl)}>
            <Download className="mr-2 h-4 w-4" />
            <span>{zh ? '导出 2-流形水密 3D .STL' : 'Download Watertight 2-Manifold .STL'}</span>
          </CommandItem>
        </CommandGroup>

        <CommandSeparator />

        <CommandGroup heading={zh ? '外观主题与偏好' : 'Appearance & Preferences'}>
          <CommandItem onSelect={() => run(() => setTheme(theme === 'dark' ? 'light' : 'dark'))}>
            {theme === 'dark' ? <Sun className="mr-2 h-4 w-4" /> : <Moon className="mr-2 h-4 w-4" />}
            <span>{theme === 'dark' ? (zh ? '切换极简浅色模式 (Light)' : 'Switch to Crisp Light Mode') : (zh ? '切换曜石黑工作室模式 (Dark)' : 'Switch to Obsidian Studio Dark')}</span>
          </CommandItem>
          {(['cobalt', 'emerald', 'copper', 'carbon'] as AccentSkin[]).map((skin) => (
            <CommandItem key={skin} onSelect={() => run(() => setAccent(skin))}>
              <Palette className="mr-2 h-4 w-4" />
              <span>{zh ? `切换强调色主题: ${skin.toUpperCase()}` : `Accent Theme: ${skin.toUpperCase()}`}</span>
            </CommandItem>
          ))}
          <CommandItem onSelect={() => run(onToggleLang)}>
            <span>{zh ? '切换界面语言 (EN / 中文)' : 'Toggle Language (EN / 中文)'}</span>
          </CommandItem>
          <CommandItem onSelect={() => run(onToggleUnit)}>
            <span>{zh ? '切换工程单位制 (SI 公制 / IP 英制)' : 'Toggle Unit System (SI / IP)'}</span>
          </CommandItem>
        </CommandGroup>
      </CommandList>
    </CommandDialog>
  )
}
