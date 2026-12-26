import React, { useEffect, useRef, useState } from 'react'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js'
import {
  Box,
  Compass,
  Expand,
  Eye,
  Flame,
  Layers,
  RotateCcw,
  Scissors,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'

export type StudioViewMode = 'solid' | 'xray' | 'explode' | 'section'

export type HxProductType =
  | 'ael'
  | 'beu'
  | 'aes'
  | 'akt'
  | 'coil'
  | 'air_cooled'
  | 'economizer'
  | 'spiral'
  | 'phe'
  | 'bphe'
  | 'double_pipe'
  | 'preheater'

export interface StudioGeomSpec {
  product: HxProductType
  // Coil / Air-cooled / Economizer
  length_mm?: number
  height_mm?: number
  rows?: number
  tube_pitch_mm?: number
  tube_od_mm?: number
  fin_od_mm?: number
  tube_material?: string
  fin_material?: string
  frame_material?: string
  flange_od_mm?: number
  flange_thk_mm?: number
  // Shell & Tube (AEL / BEU / AES / AKT)
  di_mm?: number
  total_len_mm?: number
  use_bellows?: boolean
  n_baffles?: number
  mat_shell?: string
  mat_tube?: string
  // Spiral / PHE / BPHE / Double-pipe
  diameter_mm?: number
  width_mm?: number
  turns?: number
  plate_count?: number
  mat_primary?: string
  // Preheater
  preheater_l?: number
  preheater_w?: number
  preheater_h?: number
  n_cols?: number
  n_rows?: number
  mat_casing?: string
}

export interface GlbOption {
  label: string
  path: string
}

interface Studio3DViewportProps {
  geom: StudioGeomSpec
  theme: 'dark' | 'light'
  lang: 'en' | 'zh'
  glbOptions?: GlbOption[]
  selectedGlb?: string
  onSelectGlb?: (val: string) => void
  statusBadge?: string
  heightClass?: string
  topRightExtras?: React.ReactNode
}

// ---------- Procedural 512x512 Industrial PBR Texture Factory (Zero External Assets, Zero Clay Look) ----------
interface PbrTexBundle {
  map: THREE.CanvasTexture
  roughnessMap: THREE.CanvasTexture
  bumpMap: THREE.CanvasTexture
}

const TEX_CACHE = new Map<string, PbrTexBundle>()

function getProceduralMetalTextures(kind: 'stainless' | 'copper' | 'painted_cs' | 'nd_steel' | 'machined'): PbrTexBundle {
  const cached = TEX_CACHE.get(kind)
  if (cached) return cached

  const size = 512
  const mk = () => {
    const c = document.createElement('canvas')
    c.width = size
    c.height = size
    return c
  }
  const cMap = mk()
  const cRough = mk()
  const cBump = mk()
  const gMap = cMap.getContext('2d')!
  const gRough = cRough.getContext('2d')!
  const gBump = cBump.getContext('2d')!

  const palette: Record<typeof kind, { base: string; hi: string; lo: string; rBase: number; rVar: number; brushed: boolean }> = {
    stainless: { base: '#cfd7e2', hi: '#edf2f7', lo: '#98a4b5', rBase: 58, rVar: 28, brushed: true },
    copper: { base: '#d97a49', hi: '#f2a879', lo: '#9e4c24', rBase: 46, rVar: 22, brushed: true },
    painted_cs: { base: '#253b54', hi: '#345274', lo: '#192a3d', rBase: 112, rVar: 26, brushed: false },
    nd_steel: { base: '#465364', hi: '#617185', lo: '#323c4a', rBase: 96, rVar: 34, brushed: false },
    machined: { base: '#e4eaf2', hi: '#ffffff', lo: '#b5c1d1', rBase: 36, rVar: 18, brushed: true },
  }
  const p = palette[kind]

  // Base metallic gradient (breaks flat shading immediately)
  const grad = gMap.createLinearGradient(0, 0, 0, size)
  grad.addColorStop(0, p.hi)
  grad.addColorStop(0.35, p.base)
  grad.addColorStop(0.7, p.lo)
  grad.addColorStop(1, p.base)
  gMap.fillStyle = grad
  gMap.fillRect(0, 0, size, size)

  gRough.fillStyle = `rgb(${p.rBase},${p.rBase},${p.rBase})`
  gRough.fillRect(0, 0, size, size)
  gBump.fillStyle = '#808080'
  gBump.fillRect(0, 0, size, size)

  // Deterministic LCG PRNG for consistent crisp industrial surface grain
  let seed = kind.length * 9187 + 1337
  const rnd = () => {
    seed = (seed * 1664525 + 1013904223) % 4294967296
    return seed / 4294967296
  }

  if (p.brushed) {
    // Anisotropic brushed metal streaks (horizontal grain)
    for (let i = 0; i < 1600; i++) {
      const y = rnd() * size
      const x = rnd() * size
      const w = 40 + rnd() * 260
      const alpha = 0.04 + rnd() * 0.11
      const bright = rnd() > 0.48
      gMap.fillStyle = bright ? `rgba(255,255,255,${alpha})` : `rgba(20,28,40,${alpha * 0.85})`
      gMap.fillRect(x, y, w, 1 + rnd() * 1.4)

      const rv = Math.max(15, Math.min(230, Math.round(p.rBase + (rnd() - 0.5) * p.rVar * 2)))
      gRough.fillStyle = `rgb(${rv},${rv},${rv})`
      gRough.fillRect(x, y, w, 1.3)

      const bv = Math.round(128 + (bright ? 1 : -1) * (12 + rnd() * 28))
      gBump.fillStyle = `rgb(${bv},${bv},${bv})`
      gBump.fillRect(x, y, w, 1.2)
    }
    // Subtle circumferential weld/seam band
    gMap.fillStyle = 'rgba(15,23,42,0.08)'
    gMap.fillRect(0, size * 0.495, size, 4)
    gBump.fillStyle = 'rgb(168,168,168)'
    gBump.fillRect(0, size * 0.495, size, 3)
  } else {
    // Sandblasted steel / industrial enamel powder-coat micro-pebble grain
    for (let i = 0; i < 9000; i++) {
      const x = rnd() * size
      const y = rnd() * size
      const r = 0.8 + rnd() * 2.0
      const bright = rnd() > 0.5
      gMap.fillStyle = bright ? 'rgba(255,255,255,0.045)' : 'rgba(5,10,18,0.06)'
      gMap.fillRect(x, y, r, r)
      const rv = Math.max(40, Math.min(220, Math.round(p.rBase + (rnd() - 0.5) * p.rVar * 2)))
      gRough.fillStyle = `rgb(${rv},${rv},${rv})`
      gRough.fillRect(x, y, r * 1.3, r * 1.3)
      const bv = Math.round(128 + (bright ? 1 : -1) * (10 + rnd() * 22))
      gBump.fillStyle = `rgb(${bv},${bv},${bv})`
      gBump.fillRect(x, y, r, r)
    }
  }

  const wrap = (c: HTMLCanvasElement, isColor: boolean) => {
    const t = new THREE.CanvasTexture(c)
    t.wrapS = THREE.RepeatWrapping
    t.wrapT = THREE.RepeatWrapping
    t.repeat.set(2, 2)
    if (isColor) t.colorSpace = THREE.SRGBColorSpace
    t.needsUpdate = true
    return t
  }

  const bundle: PbrTexBundle = {
    map: wrap(cMap, true),
    roughnessMap: wrap(cRough, false),
    bumpMap: wrap(cBump, false),
  }
  TEX_CACHE.set(kind, bundle)
  return bundle
}

function classifyAlloy(name?: string): 'stainless' | 'copper' | 'painted_cs' | 'nd_steel' {
  const s = String(name || '304').toLowerCase()
  if (s.includes('copper') || s.includes('紫铜') || s.includes('tp2')) return 'copper'
  if (s.includes('nd') || s.includes('09crcusb')) return 'nd_steel'
  if (s.includes('20#') || s.includes('碳钢') || s.includes('carbon')) return 'painted_cs'
  return 'stainless'
}

function disposeGroup(group: THREE.Group) {
  const geos = new Set<THREE.BufferGeometry>()
  const mats = new Set<THREE.Material>()
  group.traverse((obj) => {
    const mesh = obj as THREE.Mesh
    if (mesh.geometry) geos.add(mesh.geometry)
    if (mesh.material) {
      if (Array.isArray(mesh.material)) mesh.material.forEach((m) => mats.add(m))
      else mats.add(mesh.material)
    }
  })
  geos.forEach((g) => g.dispose())
  mats.forEach((m) => m.dispose())
  while (group.children.length) group.remove(group.children[0])
}

export function Studio3DViewport({
  geom,
  theme,
  lang,
  glbOptions = [],
  selectedGlb = 'parametric',
  onSelectGlb,
  statusBadge,
  heightClass = 'h-[430px] xl:h-[510px]',
  topRightExtras,
}: Studio3DViewportProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const [viewMode, setViewMode] = useState<StudioViewMode>('solid')
  const [sectionPct, setSectionPct] = useState<number>(0)
  const [showEdges, setShowEdges] = useState<boolean>(false)
  const [showFlow, setShowFlow] = useState<boolean>(true)
  const [statusText, setStatusText] = useState<string>(
    statusBadge || (lang === 'zh' ? 'KeyShot 级工业 PBR 3D 装配' : 'Industrial PBR 3D Assembly')
  )

  const ctxRef = useRef<{
    renderer: THREE.WebGLRenderer
    scene: THREE.Scene
    camera: THREE.PerspectiveCamera
    controls: OrbitControls
    root: THREE.Group
    floorMat: THREE.ShadowMaterial
    grid: THREE.GridHelper
    clipPlane: THREE.Plane
    rafId: number
  } | null>(null)

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false, powerPreference: 'high-performance' })
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
    renderer.shadowMap.enabled = true
    renderer.shadowMap.type = THREE.PCFSoftShadowMap
    renderer.toneMapping = THREE.ACESFilmicToneMapping
    renderer.toneMappingExposure = 1.08
    renderer.localClippingEnabled = true

    const scene = new THREE.Scene()
    const pmrem = new THREE.PMREMGenerator(renderer)
    const envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture
    scene.environment = envTex
    ;(scene as any).environmentIntensity = 0.62

    const camera = new THREE.PerspectiveCamera(34, 16 / 10, 0.05, 80)
    camera.position.set(2.45, 1.52, 2.75)

    const controls = new OrbitControls(camera, canvas)
    controls.enableDamping = true
    controls.dampingFactor = 0.06
    controls.maxDistance = 12
    controls.minDistance = 0.55

    // Three-point KeyShot Industrial Studio Lighting (Warm Key + Cool Rim + Copper Bounce)
    const keyLight = new THREE.DirectionalLight(0xfff5e8, 2.35)
    keyLight.position.set(4.8, 6.8, 4.4)
    keyLight.castShadow = true
    keyLight.shadow.mapSize.set(2048, 2048)
    keyLight.shadow.bias = -0.0004
    keyLight.shadow.radius = 3.5
    scene.add(keyLight)

    const rimLight = new THREE.DirectionalLight(0x7dd3fc, 1.55)
    rimLight.position.set(-5.2, 3.4, -4.5)
    scene.add(rimLight)

    const bounceLight = new THREE.DirectionalLight(0xfdba74, 0.65)
    bounceLight.position.set(2.5, -2.5, 4.0)
    scene.add(bounceLight)

    const hemi = new THREE.HemisphereLight(0xe2ecff, 0x1e2530, 0.42)
    scene.add(hemi)

    const floorMat = new THREE.ShadowMaterial({ opacity: 0.38 })
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(18, 18), floorMat)
    floor.rotation.x = -Math.PI / 2
    floor.position.y = -0.92
    floor.receiveShadow = true
    scene.add(floor)

    const grid = new THREE.GridHelper(10, 28, 0x334155, 0x1e293b)
    grid.position.y = -0.915
    scene.add(grid)

    const root = new THREE.Group()
    scene.add(root)
    const clipPlane = new THREE.Plane(new THREE.Vector3(-1, 0, 0), 99)

    const resize = () => {
      const parent = canvas.parentElement
      if (!parent) return
      const w = Math.max(240, parent.clientWidth)
      const h = Math.max(220, parent.clientHeight)
      renderer.setSize(w, h, false)
      camera.aspect = w / h
      camera.updateProjectionMatrix()
    }
    resize()
    const ro = new ResizeObserver(resize)
    if (canvas.parentElement) ro.observe(canvas.parentElement)

    let rafId = 0
    const tick = () => {
      rafId = requestAnimationFrame(tick)
      controls.update()
      renderer.render(scene, camera)
    }
    tick()

    ctxRef.current = { renderer, scene, camera, controls, root, floorMat, grid, clipPlane, rafId }

    return () => {
      cancelAnimationFrame(rafId)
      ro.disconnect()
      controls.dispose()
      disposeGroup(root)
      envTex.dispose()
      pmrem.dispose()
      renderer.dispose()
      ctxRef.current = null
    }
  }, [])

  // Theme sync
  useEffect(() => {
    const ctx = ctxRef.current
    if (!ctx) return
    const dark = theme === 'dark'
    ctx.scene.background = new THREE.Color(dark ? 0x0b0e14 : 0xeef2f7)
    ctx.floorMat.opacity = dark ? 0.45 : 0.18
    const mats = Array.isArray(ctx.grid.material) ? ctx.grid.material : [ctx.grid.material]
    mats.forEach((m: any, i: number) => {
      if (m.color) m.color.setHex(dark ? (i === 0 ? 0x2a3548 : 0x171e2b) : i === 0 ? 0xbdcadb : 0xdbe3ee)
    })
  }, [theme])

  // Dynamic section clipping
  useEffect(() => {
    const ctx = ctxRef.current
    if (!ctx) return
    ctx.clipPlane.constant = viewMode === 'section' ? 1.5 - (sectionPct / 100) * 3.0 : 99
  }, [viewMode, sectionPct])

  // Rebuild rich industrial PBR 3D assembly for all 12 HX types
  useEffect(() => {
    const ctx = ctxRef.current
    if (!ctx) return
    const { root, clipPlane } = ctx
    disposeGroup(root)

    if (selectedGlb && selectedGlb !== 'parametric') {
      setStatusText(lang === 'zh' ? '正在载入工业 3D GLB 模型...' : 'Loading Industrial GLB Asset...')
      const loader = new GLTFLoader()
      loader.load(
        selectedGlb,
        (gltf) => {
          const obj = gltf.scene
          const box = new THREE.Box3().setFromObject(obj)
          const sz = box.getSize(new THREE.Vector3())
          const center = box.getCenter(new THREE.Vector3())
          const maxD = Math.max(sz.x, sz.y, sz.z, 0.001)
          const sc = 1.9 / maxD
          obj.scale.setScalar(sc)
          obj.position.set(-center.x * sc, -center.y * sc, -center.z * sc)
          obj.traverse((child: any) => {
            if (child.isMesh) {
              child.castShadow = true
              child.receiveShadow = true
              if (child.material) child.material.clippingPlanes = [clipPlane]
            }
          })
          root.add(obj)
          setStatusText(`GLB · ${selectedGlb.split('/').pop()}`)
        },
        undefined,
        () => {
          if (onSelectGlb) onSelectGlb('parametric')
        }
      )
      return
    }

    const isXray = viewMode === 'xray'
    const exp = viewMode === 'explode' ? 0.36 : 0

    const makeAlloyMat = (
      alloy?: string,
      opts: { shell?: boolean; forceKind?: 'stainless' | 'copper' | 'painted_cs' | 'nd_steel' | 'machined'; opacity?: number } = {}
    ) => {
      const kind = opts.forceKind || classifyAlloy(alloy)
      const tex = getProceduralMetalTextures(kind)
      const isPainted = kind === 'painted_cs'
      const isCopper = kind === 'copper'
      const isMachined = kind === 'machined'
      const transparent = Boolean((opts.shell && isXray) || (opts.opacity !== undefined && opts.opacity < 1))
      return new THREE.MeshPhysicalMaterial({
        map: tex.map,
        roughnessMap: tex.roughnessMap,
        bumpMap: tex.bumpMap,
        bumpScale: isPainted ? 0.008 : 0.004,
        metalness: isPainted ? 0.36 : isCopper ? 0.94 : isMachined ? 0.95 : kind === 'nd_steel' ? 0.74 : 0.9,
        roughness: isPainted ? 0.42 : isCopper ? 0.2 : isMachined ? 0.16 : kind === 'nd_steel' ? 0.38 : 0.25,
        clearcoat: isPainted ? 0.45 : isCopper ? 0.3 : 0.2,
        clearcoatRoughness: 0.22,
        transparent,
        opacity: opts.shell && isXray ? 0.2 : opts.opacity ?? 1.0,
        depthWrite: !(opts.shell && isXray) && (opts.opacity === undefined || opts.opacity > 0.85),
        side: THREE.DoubleSide,
        clippingPlanes: [clipPlane],
      })
    }

    const matMachined = makeAlloyMat('316L', { forceKind: 'machined' })
    const matBolt = new THREE.MeshStandardMaterial({ color: 0xe2e8f0, metalness: 0.96, roughness: 0.18, clippingPlanes: [clipPlane] })
    const matGasket = new THREE.MeshStandardMaterial({ color: 0xb45309, metalness: 0.65, roughness: 0.45, clippingPlanes: [clipPlane] })
    const matEpdm = new THREE.MeshStandardMaterial({ color: 0x18181b, metalness: 0.1, roughness: 0.85, clippingPlanes: [clipPlane] })
    const matHotRing = new THREE.MeshStandardMaterial({ color: 0xf97316, emissive: 0x7c2d12, emissiveIntensity: 0.35, metalness: 0.3, roughness: 0.35, clippingPlanes: [clipPlane] })
    const matColdRing = new THREE.MeshStandardMaterial({ color: 0x0ea5e9, emissive: 0x0c4a6e, emissiveIntensity: 0.35, metalness: 0.3, roughness: 0.35, clippingPlanes: [clipPlane] })
    const matHotFlow = new THREE.MeshPhysicalMaterial({ color: 0xf97316, emissive: 0xea580c, emissiveIntensity: 0.45, transparent: true, opacity: 0.32, roughness: 0.2, depthWrite: false, clippingPlanes: [clipPlane] })
    const matColdFlow = new THREE.MeshPhysicalMaterial({ color: 0x0ea5e9, emissive: 0x0284c7, emissiveIntensity: 0.45, transparent: true, opacity: 0.32, roughness: 0.2, depthWrite: false, clippingPlanes: [clipPlane] })
    const matFrameDark = makeAlloyMat('20#', { forceKind: 'painted_cs' })

    const edgeColor = theme === 'dark' ? 0x64748b : 0x334155
    const addMesh = (
      geo: THREE.BufferGeometry,
      mat: THREE.Material,
      pos: [number, number, number] = [0, 0, 0],
      rot: [number, number, number] = [0, 0, 0],
      withEdge = false
    ) => {
      const m = new THREE.Mesh(geo, mat)
      m.position.set(pos[0], pos[1], pos[2])
      m.rotation.set(rot[0], rot[1], rot[2])
      m.castShadow = true
      m.receiveShadow = true
      root.add(m)
      if (withEdge && showEdges) {
        const edges = new THREE.LineSegments(
          new THREE.EdgesGeometry(geo, 32),
          new THREE.LineBasicMaterial({ color: edgeColor, transparent: true, opacity: 0.32, clippingPlanes: [clipPlane] })
        )
        edges.position.copy(m.position)
        edges.rotation.copy(m.rotation)
        root.add(edges)
      }
      return m
    }

    // Reusable Detailed Bolted Flange Builder (weld neck + machined disc + hex bolt ring + gasket)
    const addBoltedFlange = (
      pos: [number, number, number],
      rot: [number, number, number],
      outerR: number,
      innerR: number,
      thk: number,
      nBolts: number,
      neckLen = 0.08,
      ringMat?: THREE.Material
    ) => {
      const grp = new THREE.Group()
      grp.position.set(pos[0], pos[1], pos[2])
      grp.rotation.set(rot[0], rot[1], rot[2])

      // Weld neck collar
      if (neckLen > 0) {
        const neck = new THREE.Mesh(new THREE.CylinderGeometry(innerR * 1.15, innerR * 1.32, neckLen, 24), matMachined)
        neck.position.y = -neckLen * 0.5 - thk * 0.5
        neck.castShadow = true
        grp.add(neck)
        if (ringMat && showFlow) {
          const collar = new THREE.Mesh(new THREE.TorusGeometry(innerR * 1.24, Math.max(0.007, innerR * 0.09), 10, 24), ringMat)
          collar.rotation.x = Math.PI / 2
          collar.position.y = -neckLen * 0.55 - thk * 0.5
          grp.add(collar)
        }
      }
      // Flange disc
      const disc = new THREE.Mesh(new THREE.CylinderGeometry(outerR, outerR, thk, 32), matMachined)
      disc.castShadow = true
      grp.add(disc)
      // Bore recess dark ring
      const bore = new THREE.Mesh(new THREE.CylinderGeometry(innerR, innerR, thk + 0.004, 24), matEpdm)
      grp.add(bore)
      // Spiral-wound gasket ring
      const gask = new THREE.Mesh(new THREE.CylinderGeometry(outerR * 0.78, outerR * 0.78, thk * 0.25, 28), matGasket)
      gask.position.y = thk * 0.55
      grp.add(gask)
      // Hex bolt studs + nuts around PCD
      const pcdR = outerR * 0.82
      const boltR = Math.max(0.008, outerR * 0.085)
      const boltGeo = new THREE.CylinderGeometry(boltR, boltR, thk * 2.1, 6)
      for (let i = 0; i < nBolts; i++) {
        const ang = (2 * Math.PI * (i + 0.5)) / nBolts
        const b = new THREE.Mesh(boltGeo, matBolt)
        b.position.set(Math.cos(ang) * pcdR, 0, Math.sin(ang) * pcdR)
        grp.add(b)
      }
      root.add(grp)
    }

    // Reusable 2:1 Ellipsoidal Head (LatheGeometry)
    const makeEllipsoidalHeadGeo = (R: number) => {
      const pts: THREE.Vector2[] = []
      for (let i = 0; i <= 18; i++) {
        const t = (i / 18) * (Math.PI / 2)
        pts.push(new THREE.Vector2(R * Math.sin(t), R * 0.5 * Math.cos(t)))
      }
      pts.push(new THREE.Vector2(R, -R * 0.08))
      return new THREE.LatheGeometry(pts, 36)
    }

    // Reusable Reinforced Twin Saddles
    const addTwinSaddles = (R: number, spanHalf: number) => {
      const legH = Math.max(0.18, R * 0.55)
      const baseY = -R - legH * 0.52
      for (const sx of [-spanHalf, spanHalf]) {
        addMesh(new THREE.BoxGeometry(0.11, legH, R * 1.48), matFrameDark, [sx, baseY, 0], [0, 0, 0], true)
        addMesh(new THREE.BoxGeometry(0.18, 0.025, R * 1.65), matMachined, [sx, -R - legH + 0.015, 0], [0, 0, 0], true)
        // 3 Stiffener web ribs per saddle
        for (const rz of [-R * 0.52, 0, R * 0.52]) {
          addMesh(new THREE.BoxGeometry(0.15, legH * 0.85, 0.018), matFrameDark, [sx, baseY, rz])
        }
      }
    }

    const prod = geom.product

    // ==================== 1-4. SHELL & TUBE FAMILY (AEL / BEU / AES / AKT) ====================
    if (prod === 'ael' || prod === 'beu' || prod === 'aes' || prod === 'akt') {
      const di = Number(geom.di_mm || 600)
      const totL = Number(geom.total_len_mm || 3800)
      const sc = 2.35 / Math.max(totL, 1600)
      const R = Math.min(0.42, Math.max(0.22, (di * 0.5) * sc))
      const L = Math.max(1.45, totL * sc * 0.72)
      const isKettle = prod === 'akt'
      const shellR = isKettle ? R * 1.48 : R

      const shellMat = makeAlloyMat(geom.mat_shell || '304', { shell: true, opacity: isXray ? 0.2 : 1.0 })
      const tubeMat = makeAlloyMat(geom.mat_tube || (prod === 'beu' ? 'Copper' : '316L'))
      const baffleMat = makeAlloyMat('304', { forceKind: 'machined' })

      // Main Shell Cylinder (rotated along X)
      if (isKettle) {
        // Eccentric enlarged kettle shell + tapered reducer cone on left
        addMesh(new THREE.CylinderGeometry(shellR, shellR, L * 0.76, 40), shellMat, [L * 0.12, (shellR - R) * 0.55, 0], [0, 0, Math.PI / 2], true)
        addMesh(new THREE.CylinderGeometry(shellR, R, L * 0.24, 40), shellMat, [-L * 0.38, (shellR - R) * 0.25, 0], [0, 0, Math.PI / 2], true)
        // Internal liquid overflow weir
        addMesh(new THREE.BoxGeometry(0.025, shellR * 1.05, shellR * 1.75), baffleMat, [L * 0.32, (shellR - R) * 0.15, 0])
      } else {
        addMesh(new THREE.CylinderGeometry(R, R, L, 40), shellMat, [0, 0, 0], [0, 0, Math.PI / 2], true)
      }

      // Multi-wave Expansion Bellows (AEL when enabled)
      if (prod === 'ael' && geom.use_bellows !== false) {
        for (let w = -1.5; w <= 1.5; w += 1) {
          addMesh(new THREE.TorusGeometry(R * 1.09, R * 0.065, 14, 36), matMachined, [w * R * 0.15, 0, 0], [0, Math.PI / 2, 0])
        }
      }

      // Main Girth Bolted Flanges + 2:1 Ellipsoidal Heads
      const headGeo = makeEllipsoidalHeadGeo(R)
      const rearHeadGeo = makeEllipsoidalHeadGeo(prod === 'aes' ? R * 1.12 : shellR)
      const headOffsetL = -L * 0.5 - exp * 0.55
      const headOffsetR = L * 0.5 + exp * 0.55

      // Front bonnet channel + 2:1 ellipsoidal head + 16-bolt girth flange
      addBoltedFlange([-L * 0.5, 0, 0], [0, 0, Math.PI / 2], R * 1.24, R * 0.92, 0.055, 16, 0)
      addMesh(new THREE.CylinderGeometry(R, R, R * 0.65, 36), shellMat, [headOffsetL - R * 0.35, 0, 0], [0, 0, Math.PI / 2], true)
      addMesh(headGeo, shellMat, [headOffsetL - R * 0.68, 0, 0], [0, 0, Math.PI / 2], true)

      // Rear head (AES enlarged floating-head shell cover / BEU welded / AEL bolted)
      if (prod === 'aes') {
        addBoltedFlange([L * 0.5, 0, 0], [0, 0, -Math.PI / 2], R * 1.32, R * 0.98, 0.065, 20, 0)
        addMesh(new THREE.CylinderGeometry(R * 1.12, R * 1.12, R * 0.72, 36), shellMat, [headOffsetR + R * 0.36, 0, 0], [0, 0, Math.PI / 2], true)
        addMesh(rearHeadGeo, shellMat, [headOffsetR + R * 0.72, 0, 0], [0, 0, -Math.PI / 2], true)
      } else if (prod === 'ael') {
        addBoltedFlange([L * 0.5, 0, 0], [0, 0, -Math.PI / 2], R * 1.24, R * 0.92, 0.055, 16, 0)
        addMesh(new THREE.CylinderGeometry(R, R, R * 0.55, 36), shellMat, [headOffsetR + R * 0.28, 0, 0], [0, 0, Math.PI / 2], true)
        addMesh(headGeo, shellMat, [headOffsetR + R * 0.55, 0, 0], [0, 0, -Math.PI / 2], true)
      } else {
        addMesh(rearHeadGeo, shellMat, [L * 0.5, isKettle ? (shellR - R) * 0.55 : 0, 0], [0, 0, -Math.PI / 2], true)
      }

      // Internal Bundle (Slides out on Exploded mode for BEU/AES/AKT!)
      const bundleShiftX = prod === 'ael' ? 0 : exp * 1.05
      const tubeLen = prod === 'ael' ? L * 0.98 : L * 0.84
      const tGeo = new THREE.CylinderGeometry(0.013, 0.013, tubeLen, 10)
      tGeo.rotateZ(Math.PI / 2)
      const rings = [0, 0.28, 0.56, 0.78]
      const counts = [1, 6, 12, 18]
      rings.forEach((rf, ri) => {
        const cnt = counts[ri]
        for (let i = 0; i < cnt; i++) {
          const ang = (2 * Math.PI * i) / cnt
          const ty = rf * R * Math.cos(ang)
          const tz = rf * R * Math.sin(ang)
          addMesh(tGeo, tubeMat, [bundleShiftX - (prod === 'ael' ? 0 : L * 0.06), ty, tz])
        }
      })
      // U-bends on rear for BEU / AKT
      if (prod === 'beu' || prod === 'akt') {
        for (let b = 0; b < 7; b++) {
          const rBend = 0.04 + b * (R * 0.1)
          const uGeo = new THREE.TorusGeometry(rBend, 0.013, 8, 16, Math.PI)
          addMesh(uGeo, tubeMat, [bundleShiftX + L * 0.36, 0, (b - 3) * 0.04], [0, 0, -Math.PI / 2])
        }
      }
      // Internal Floating Head Cap for AES
      if (prod === 'aes') {
        const fCap = makeEllipsoidalHeadGeo(R * 0.86)
        addMesh(fCap, matMachined, [bundleShiftX + L * 0.42, 0, 0], [0, 0, -Math.PI / 2])
      }
      // Segmental Baffles (with real 25% cut!) + Tie Rods
      const nBaf = Math.min(8, Math.max(4, Number(geom.n_baffles || 6)))
      const bafShape = new THREE.Shape()
      bafShape.absarc(0, 0, R * 0.94, -Math.PI * 0.65, Math.PI * 0.65, false)
      bafShape.closePath()
      const bafGeo = new THREE.ExtrudeGeometry(bafShape, { depth: 0.012, bevelEnabled: false })
      for (let i = 0; i < nBaf; i++) {
        const bx = bundleShiftX - L * 0.38 + (i / (nBaf - 1)) * (L * 0.72)
        addMesh(bafGeo, baffleMat, [bx, 0, 0], [0, Math.PI / 2, i % 2 === 0 ? 0 : Math.PI])
      }

      // Shell & Tube Bolted Nozzles with Hot/Cold Flow Rings & Reinforcing Pads
      const nR = Math.max(0.05, R * 0.22)
      const topY = isKettle ? shellR + (shellR - R) * 0.55 : R
      // Shell inlet (top left, hot) & outlet (bottom right, cold)
      addMesh(new THREE.CylinderGeometry(nR * 1.55, nR * 1.65, 0.025, 24), matMachined, [-L * 0.32, topY - 0.01, 0])
      addBoltedFlange([-L * 0.32, topY + 0.16, 0], [0, 0, 0], nR * 1.7, nR * 0.85, 0.032, 8, 0.16, matHotRing)
      addBoltedFlange([L * 0.32, -(isKettle ? shellR - (shellR - R) * 0.55 : R) - 0.16, 0], [Math.PI, 0, 0], nR * 1.7, nR * 0.85, 0.032, 8, 0.16, matColdRing)
      // Tube-side nozzles on front channel
      addBoltedFlange([headOffsetL - R * 0.35, R + 0.15, 0], [0, 0, 0], nR * 1.55, nR * 0.78, 0.03, 8, 0.15, matColdRing)
      addBoltedFlange([headOffsetL - R * 0.35, -R - 0.15, 0], [Math.PI, 0, 0], nR * 1.55, nR * 0.78, 0.03, 8, 0.15, matHotRing)

      // Optional glowing fluid streamlines in X-ray / Flow mode
      if (showFlow && isXray) {
        addMesh(new THREE.CylinderGeometry(R * 0.65, R * 0.65, L * 0.88, 20), matHotFlow, [0, 0, 0], [0, 0, Math.PI / 2])
      }

      addTwinSaddles(isKettle ? shellR * 0.85 : R, L * 0.28)
      const titles: Record<string, [string, string]> = {
        ael: ['AEL 固定管板管壳 · 工业 PBR 装配', 'TEMA AEL Fixed-Tubesheet · Industrial PBR'],
        beu: ['BEU U型管管壳 · 工业 PBR 装配', 'TEMA BEU U-Tube · Industrial PBR'],
        aes: ['AES 浮头可抽芯管壳 · 工业 PBR 装配', 'TEMA AES Floating-Head · Industrial PBR'],
        akt: ['AKT 釜式重沸器 · 工业 PBR 装配', 'TEMA AKT Kettle Reboiler · Industrial PBR'],
      }
      setStatusText(statusBadge || (lang === 'zh' ? titles[prod][0] : titles[prod][1]))
    }

    // ==================== 5. SPIRAL PLATE HX (Real Extruded Archimedes Double Spiral!) ====================
    else if (prod === 'spiral') {
      const D = Number(geom.diameter_mm || 1000)
      const W = Number(geom.width_mm || 600)
      const sc = 1.48 / Math.max(D, W, 600)
      const R = Math.min(0.68, D * 0.5 * sc)
      const H = Math.max(0.55, W * sc)
      const shellMat = makeAlloyMat(geom.mat_primary || '304', { shell: true, opacity: isXray ? 0.22 : 0.95 })
      const plateMat = makeAlloyMat(geom.mat_primary || '316L')

      // Outer cylindrical shell rim + open annular bolted flange ring (reveals coiled Archimedes double-spiral clearly!)
      addMesh(new THREE.CylinderGeometry(R, R, H, 48, 1, true), shellMat, [0, 0, 0], [0, 0, 0], true)
      const rimShape = new THREE.Shape()
      rimShape.absarc(0, 0, R * 1.13, 0, Math.PI * 2, false)
      const rimHole = new THREE.Path()
      rimHole.absarc(0, 0, R * 0.91, 0, Math.PI * 2, true)
      rimShape.holes.push(rimHole)
      const rimGeo = new THREE.ExtrudeGeometry(rimShape, { depth: 0.042, bevelEnabled: false, curveSegments: 40 })
      rimGeo.rotateX(-Math.PI / 2)
      addMesh(rimGeo, matMachined, [0, H * 0.5 - 0.01 + exp * 0.45, 0], [0, 0, 0], true)
      // 20 peripheral hex bolts along the spiral cover flange ring
      const rimBoltGeo = new THREE.CylinderGeometry(0.015, 0.015, 0.095, 6)
      for (let i = 0; i < 20; i++) {
        const ba = (2 * Math.PI * i) / 20
        addMesh(rimBoltGeo, matBolt, [Math.cos(ba) * R * 1.03, H * 0.5 + 0.01 + exp * 0.45, Math.sin(ba) * R * 1.03])
      }
      // Translucent inspection cover glass in X-ray/Exploded + solid bottom plate
      if (isXray || exp > 0) {
        addMesh(new THREE.CylinderGeometry(R * 0.91, R * 0.91, 0.015, 40), shellMat, [0, H * 0.5 + 0.02 + exp * 0.55, 0])
      }
      addMesh(new THREE.CylinderGeometry(R * 1.1, R * 1.1, 0.045, 40), matMachined, [0, -H * 0.5 - 0.02, 0])
      // Center spiral divider core tube
      addMesh(new THREE.CylinderGeometry(R * 0.16, R * 0.16, H * 1.04, 24), matMachined, [0, 0, 0])

      // REAL Archimedes Double-Spiral Ribbons visible clearly from ISO & top view!
      const turns = Math.min(6, Math.max(4, Math.round(Number(geom.turns || 10) / 2)))
      for (const offsetAng of [0, Math.PI]) {
        const pts: THREE.Vector3[] = []
        const steps = 110
        for (let k = 0; k <= steps; k++) {
          const frac = k / steps
          const ang = offsetAng + frac * turns * Math.PI * 2
          const rad = R * (0.16 + frac * 0.74)
          pts.push(new THREE.Vector3(Math.cos(ang) * rad, 0, Math.sin(ang) * rad))
        }
        const curve = new THREE.CatmullRomCurve3(pts)
        const ribbon = new THREE.TubeGeometry(curve, 120, 0.011, 6, false)
        ribbon.scale(1, H * 40, 1)
        addMesh(ribbon, offsetAng === 0 ? plateMat : matMachined, [0, 0, 0])
        if (showFlow) {
          const flowTube = new THREE.TubeGeometry(curve, 96, 0.018, 8, false)
          addMesh(flowTube, offsetAng === 0 ? matHotRing : matColdRing, [0, H * 0.47, 0])
        }
      }
      // Tangential bolted nozzles + top central axial nozzle
      const nR = R * 0.14
      addBoltedFlange([R + 0.14, H * 0.18, R * 0.45], [0, 0, -Math.PI / 2], nR * 1.65, nR * 0.85, 0.03, 8, 0.18, matHotRing)
      addBoltedFlange([-(R + 0.14), -H * 0.18, -R * 0.45], [0, 0, Math.PI / 2], nR * 1.65, nR * 0.85, 0.03, 8, 0.18, matColdRing)
      addBoltedFlange([0, H * 0.5 + 0.22 + exp * 0.5, 0], [0, 0, 0], nR * 1.55, nR * 0.8, 0.03, 8, 0.2, matHotRing)
      // 4 Industrial Support Legs
      for (let i = 0; i < 4; i++) {
        const a = (i * Math.PI) / 2 + Math.PI / 4
        addMesh(new THREE.BoxGeometry(0.08, 0.34, 0.08), matFrameDark, [Math.cos(a) * R * 0.78, -H * 0.5 - 0.17, Math.sin(a) * R * 0.78])
      }
      setStatusText(statusBadge || (lang === 'zh' ? '螺旋板换热器 · 真实阿基米德双螺旋 3D' : 'Spiral Plate HX · Archimedes Double-Spiral PBR'))
    }

    // ==================== 6. GASKETED PLATE HX (PHE) ====================
    else if (prod === 'phe') {
      const nPlates = Math.min(28, Math.max(12, Number(geom.plate_count || 22)))
      const H = 1.25
      const W = 0.62
      const packLen = Math.min(1.15, 0.25 + nPlates * 0.028)
      const plateMat = makeAlloyMat(geom.mat_primary || '316L')

      // Industrial Painted Fixed & Movable Frame Plates (Deep Industrial Blue-Steel)
      addMesh(new THREE.BoxGeometry(0.085, H, W), matFrameDark, [-packLen * 0.5 - 0.045, 0, 0], [0, 0, 0], true)
      addMesh(new THREE.BoxGeometry(0.075, H, W), matFrameDark, [packLen * 0.5 + 0.04 + exp * 0.55, 0, 0], [0, 0, 0], true)
      // Rear support column + upper/lower stainless carrying & guide bars
      const barLen = packLen + 0.55
      addMesh(new THREE.BoxGeometry(0.07, H * 1.02, 0.12), matFrameDark, [packLen * 0.5 + 0.48, 0, 0], [0, 0, 0], true)
      addMesh(new THREE.BoxGeometry(barLen, 0.055, 0.055), matMachined, [0.22, H * 0.48, 0])
      addMesh(new THREE.BoxGeometry(barLen, 0.045, 0.045), matMachined, [0.22, -H * 0.48, 0])

      // Chevron Corrugated Stainless Plate Pack + Black EPDM Gaskets
      const pGeo = new THREE.BoxGeometry(0.014, H * 0.88, W * 0.88)
      const gGeo = new THREE.BoxGeometry(0.008, H * 0.9, W * 0.9)
      for (let i = 0; i < nPlates; i++) {
        const px = -packLen * 0.46 + (i / (nPlates - 1)) * (packLen * 0.92) + (i / nPlates) * exp * 0.35
        addMesh(pGeo, plateMat, [px, 0, 0])
        if (i % 2 === 0) addMesh(gGeo, matEpdm, [px + 0.01, 0, 0])
      }
      // 8 Full-Threaded Clamping Tie-Bolts
      const tieGeo = new THREE.CylinderGeometry(0.016, 0.016, packLen + 0.36, 12)
      tieGeo.rotateZ(Math.PI / 2)
      for (const ty of [-H * 0.38, -H * 0.13, H * 0.13, H * 0.38]) {
        for (const tz of [-W * 0.44, W * 0.44]) {
          addMesh(tieGeo, matBolt, [0.06, ty, tz])
        }
      }
      // 4 Corner Bolted Port Flanges
      const fx = -packLen * 0.5 - 0.17
      addBoltedFlange([fx, H * 0.34, W * 0.25], [0, 0, Math.PI / 2], 0.105, 0.052, 0.025, 8, 0.1, matHotRing)
      addBoltedFlange([fx, -H * 0.34, W * 0.25], [0, 0, Math.PI / 2], 0.105, 0.052, 0.025, 8, 0.1, matHotRing)
      addBoltedFlange([fx, H * 0.34, -W * 0.25], [0, 0, Math.PI / 2], 0.105, 0.052, 0.025, 8, 0.1, matColdRing)
      addBoltedFlange([fx, -H * 0.34, -W * 0.25], [0, 0, Math.PI / 2], 0.105, 0.052, 0.025, 8, 0.1, matColdRing)
      setStatusText(statusBadge || (lang === 'zh' ? '可拆式板式换热器 (PHE) · 工业 PBR 装配' : 'Gasketed Plate HX (PHE) · Industrial PBR'))
    }

    // ==================== 7. BRAZED PLATE HX (BPHE) ====================
    else if (prod === 'bphe') {
      const H = 1.15
      const W = 0.46
      const D = 0.42
      const ssMat = makeAlloyMat('316L')
      const cuMat = makeAlloyMat('Copper')
      // Front/rear stainless cover plates + alternating 316L & copper-brazed seams
      addMesh(new THREE.BoxGeometry(0.024, H, W), ssMat, [-D * 0.5, 0, 0], [0, 0, 0], true)
      addMesh(new THREE.BoxGeometry(0.024, H, W), ssMat, [D * 0.5, 0, 0], [0, 0, 0], true)
      for (let i = 0; i < 18; i++) {
        const px = -D * 0.45 + (i / 17) * (D * 0.9)
        addMesh(new THREE.BoxGeometry(0.012, H * 0.98, W * 0.98), i % 2 === 0 ? ssMat : cuMat, [px, 0, 0])
      }
      // 4 Copper-Brazed Port Connections
      for (const [py, pz, rm] of [
        [H * 0.35, W * 0.25, matHotRing],
        [-H * 0.35, W * 0.25, matHotRing],
        [H * 0.35, -W * 0.25, matColdRing],
        [-H * 0.35, -W * 0.25, matColdRing],
      ] as Array<[number, number, THREE.Material]>) {
        addMesh(new THREE.CylinderGeometry(0.042, 0.042, 0.15, 20), cuMat, [-D * 0.5 - 0.08, py, pz], [0, 0, Math.PI / 2])
        if (showFlow) addMesh(new THREE.TorusGeometry(0.048, 0.008, 8, 20), rm, [-D * 0.5 - 0.06, py, pz], [0, Math.PI / 2, 0])
      }
      setStatusText(statusBadge || (lang === 'zh' ? '紫铜真空钎焊板式 (BPHE) · 工业 PBR 装配' : 'Copper-Brazed Plate HX (BPHE) · Industrial PBR'))
    }

    // ==================== 8. DOUBLE-PIPE HAIRPIN HX ====================
    else if (prod === 'double_pipe') {
      const L = 2.05
      const outerMat = makeAlloyMat(geom.mat_shell || '20#', { shell: true, opacity: isXray ? 0.24 : 1.0 })
      const innerMat = makeAlloyMat(geom.mat_tube || '316L')
      const levels = [-0.34, 0, 0.34]
      levels.forEach((ly, idx) => {
        // Upper & lower hairpin legs
        for (const dz of [-0.15, 0.15]) {
          addMesh(new THREE.CylinderGeometry(0.068, 0.068, L, 24), outerMat, [0, ly, dz], [0, 0, Math.PI / 2], true)
          addMesh(new THREE.CylinderGeometry(0.036, 0.036, L + 0.08, 16), innerMat, [0, ly, dz], [0, 0, Math.PI / 2])
        }
        // 180-degree return bend housing on right + bolted closure flange
        addMesh(new THREE.TorusGeometry(0.15, 0.068, 14, 24, Math.PI), outerMat, [L * 0.5, ly, 0], [Math.PI / 2, 0, -Math.PI / 2])
        addBoltedFlange([-L * 0.5, ly, -0.15], [0, 0, Math.PI / 2], 0.11, 0.048, 0.025, 8, 0.06, idx === 0 ? matHotRing : undefined)
        addBoltedFlange([-L * 0.5, ly, 0.15], [0, 0, Math.PI / 2], 0.11, 0.048, 0.025, 8, 0.06, idx === 2 ? matColdRing : undefined)
      })
      // Support Steel Frames
      for (const sx of [-L * 0.32, L * 0.32]) {
        addMesh(new THREE.BoxGeometry(0.07, 1.05, 0.52), matFrameDark, [sx, -0.05, 0], [0, 0, 0], true)
      }
      setStatusText(statusBadge || (lang === 'zh' ? '高压套管/发夹式换热器 · 工业 PBR 装配' : 'Double-Pipe Hairpin HX · Industrial PBR'))
    }

    // ==================== 9. AIR-COOLED HX (API 661 FIN-FAN) ====================
    else if (prod === 'air_cooled') {
      const L = 2.15
      const W = 1.15
      const H = 0.24
      const finMat = makeAlloyMat(geom.fin_material || 'Copper')
      const tubeMat = makeAlloyMat(geom.tube_material || '304')
      // Open-Top API 661 Finned Tube Bay: 2 heavy blue side-frame beams + exposed brushed copper fins & stainless tubes!
      addMesh(new THREE.BoxGeometry(L, H * 1.08, 0.06), matFrameDark, [0, 0.35 + exp * 0.15, W * 0.5], [0, 0, 0], true)
      addMesh(new THREE.BoxGeometry(L, H * 1.08, 0.06), matFrameDark, [0, 0.35 + exp * 0.15, -W * 0.5], [0, 0, 0], true)
      // Top hail/tube-support crossbars
      for (const bx of [-L * 0.25, 0, L * 0.25]) {
        addMesh(new THREE.BoxGeometry(0.035, 0.035, W), matMachined, [bx, 0.47 + exp * 0.15, 0])
      }
      for (let i = 0; i < 24; i++) {
        addMesh(new THREE.BoxGeometry(0.012, H * 0.88, W * 0.9), finMat, [-L * 0.46 + (i / 23) * (L * 0.92), 0.35 + exp * 0.15, 0])
      }
      for (let r = 0; r < 7; r++) {
        const rz = -W * 0.39 + (r / 6) * (W * 0.78)
        addMesh(new THREE.CylinderGeometry(0.024, 0.024, L + 0.14, 12), tubeMat, [0, 0.4 + exp * 0.15, rz], [0, 0, Math.PI / 2])
        addMesh(new THREE.CylinderGeometry(0.024, 0.024, L + 0.14, 12), tubeMat, [0, 0.3 + exp * 0.15, rz], [0, 0, Math.PI / 2])
      }
      // Header boxes + bolted nozzle flanges
      addMesh(new THREE.BoxGeometry(0.16, H * 1.12, W * 1.02), matMachined, [-L * 0.5 - 0.08 - exp * 0.3, 0.35, 0], [0, 0, 0], true)
      addMesh(new THREE.BoxGeometry(0.16, H * 1.12, W * 1.02), matMachined, [L * 0.5 + 0.08 + exp * 0.3, 0.35, 0], [0, 0, 0], true)
      addBoltedFlange([-L * 0.5 - 0.08, 0.62, 0], [0, 0, 0], 0.13, 0.065, 0.03, 8, 0.14, matHotRing)
      addBoltedFlange([L * 0.5 + 0.08, 0.62, 0], [0, 0, 0], 0.13, 0.065, 0.03, 8, 0.14, matColdRing)
      // Plenum Chamber + 2 Industrial Multi-Blade Axial Fans underneath
      addMesh(new THREE.BoxGeometry(L * 0.94, 0.34, W * 0.94), matFrameDark, [0, 0.05, 0], [0, 0, 0], true)
      for (const fx of [-L * 0.24, L * 0.24]) {
        addMesh(new THREE.CylinderGeometry(0.38, 0.42, 0.18, 28, 1, true), matMachined, [fx, -0.21, 0])
        addMesh(new THREE.CylinderGeometry(0.09, 0.09, 0.22, 16), matFrameDark, [fx, -0.24, 0])
        for (let b = 0; b < 6; b++) {
          const ang = (b * Math.PI) / 3
          const blade = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.015, 0.08), matMachined)
          blade.position.set(fx + Math.cos(ang) * 0.19, -0.22, Math.sin(ang) * 0.19)
          blade.rotation.set(0.28, -ang, 0)
          root.add(blade)
        }
      }
      // 4 I-Beam Structural Legs
      for (const lx of [-L * 0.46, L * 0.46]) {
        for (const lz of [-W * 0.45, W * 0.45]) {
          addMesh(new THREE.BoxGeometry(0.08, 0.95, 0.08), matFrameDark, [lx, -0.4, lz])
        }
      }
      setStatusText(statusBadge || (lang === 'zh' ? 'API 661 鼓风空冷器 · 工业 PBR 装配' : 'API 661 Air-Cooled HX · Industrial PBR'))
    }

    // ==================== 10. H-FIN FLUE ECONOMIZER ====================
    else if (prod === 'economizer') {
      const L = 1.85
      const H = 1.1
      const W = 0.85
      const casingMat = makeAlloyMat('ND钢', { shell: true, opacity: isXray ? 0.2 : 0.45 })
      const hFinMat = makeAlloyMat('09CrCuSb')
      const tubeMat = makeAlloyMat(geom.tube_material || '20#')
      addMesh(new THREE.BoxGeometry(L, H, W), casingMat, [0, 0, 0], [0, 0, 0], true)
      // Structural Flange Frames top & bottom
      addMesh(new THREE.BoxGeometry(L * 1.06, 0.05, W * 1.06), matFrameDark, [0, H * 0.5, 0])
      addMesh(new THREE.BoxGeometry(L * 1.06, 0.05, W * 1.06), matFrameDark, [0, -H * 0.5, 0])
      // Inline H-Type Double-Square Steel Fins + Serpentine U-Return Bends
      for (let r = -2; r <= 2; r++) {
        const py = r * 0.18
        for (let c = -1; c <= 1; c++) {
          const pz = c * 0.24
          addMesh(new THREE.CylinderGeometry(0.022, 0.022, L * 1.06, 12), tubeMat, [0, py, pz], [0, 0, Math.PI / 2])
          for (let f = 0; f < 16; f++) {
            addMesh(new THREE.BoxGeometry(0.008, 0.13, 0.17), hFinMat, [-L * 0.44 + (f / 15) * (L * 0.88), py, pz])
          }
        }
        if (r < 2) {
          const sideX = r % 2 === 0 ? L * 0.53 : -L * 0.53
          for (let c = -1; c <= 1; c++) {
            addMesh(new THREE.TorusGeometry(0.09, 0.022, 8, 14, Math.PI), tubeMat, [sideX, py + 0.09, c * 0.24], [0, 0, r % 2 === 0 ? -Math.PI / 2 : Math.PI / 2])
          }
        }
      }
      addBoltedFlange([-L * 0.62, -0.36, 0], [0, 0, Math.PI / 2], 0.12, 0.058, 0.028, 8, 0.1, matColdRing)
      addBoltedFlange([L * 0.62, 0.36, 0], [0, 0, -Math.PI / 2], 0.12, 0.058, 0.028, 8, 0.1, matHotRing)
      setStatusText(statusBadge || (lang === 'zh' ? 'H型鳍片烟气省煤器 · 工业 PBR 装配' : 'H-Fin Flue Economizer · Industrial PBR'))
    }

    // ==================== 11. ND STEEL AIR PREHEATER ====================
    else if (prod === 'preheater') {
      const pl = Number(geom.preheater_l || 1600)
      const pw = Number(geom.preheater_w || 1200)
      const ph = Number(geom.preheater_h || 1800)
      const sc = 1.42 / Math.max(pl, pw, ph, 800)
      const L = pl * sc
      const W = pw * sc
      const H = ph * sc
      const casingMat = makeAlloyMat(geom.mat_casing || 'ND钢', { shell: true, opacity: isXray ? 0.16 : 0.42 })
      const frameMat = makeAlloyMat(geom.mat_casing || 'ND钢')
      const tubeMat = makeAlloyMat(geom.mat_tube || 'ND钢')

      addMesh(new THREE.BoxGeometry(L, H, W), casingMat, [0, 0, 0], [0, 0, 0], true)
      // Upper & lower heavy tubesheets + corner angle stiffeners
      addMesh(new THREE.BoxGeometry(L * 1.07, 0.05, W * 1.07), matMachined, [0, H * 0.5, 0], [0, 0, 0], true)
      addMesh(new THREE.BoxGeometry(L * 1.07, 0.05, W * 1.07), matMachined, [0, -H * 0.5, 0], [0, 0, 0], true)
      for (const sx of [-L * 0.5, L * 0.5]) {
        for (const sz of [-W * 0.5, W * 0.5]) {
          addMesh(new THREE.BoxGeometry(0.045, H, 0.045), matFrameDark, [sx, 0, sz])
        }
      }
      // Top & bottom flue gas transition hoppers
      const hopGeo = new THREE.CylinderGeometry(Math.min(L, W) * 0.34, Math.min(L, W) * 0.65, H * 0.24, 4)
      hopGeo.rotateY(Math.PI / 4)
      addMesh(hopGeo, frameMat, [0, H * 0.62 + exp * 0.45, 0], [0, 0, 0], true)
      const hopBot = hopGeo.clone()
      hopBot.rotateX(Math.PI)
      addMesh(hopBot, frameMat, [0, -(H * 0.62 + exp * 0.45), 0], [0, 0, 0], true)

      // Side air plenums with hot/cold trim + inspection cleanout door
      addMesh(new THREE.BoxGeometry(L * 0.22, H * 0.32, W * 0.74), frameMat, [L * 0.61 + exp * 0.25, H * 0.24, 0], [0, 0, 0], true)
      addMesh(new THREE.BoxGeometry(L * 0.22, H * 0.32, W * 0.74), frameMat, [L * 0.61 + exp * 0.25, -H * 0.24, 0], [0, 0, 0], true)
      if (showFlow) {
        addMesh(new THREE.BoxGeometry(0.02, H * 0.28, W * 0.76), matHotRing, [L * 0.72 + exp * 0.25, H * 0.24, 0])
        addMesh(new THREE.BoxGeometry(0.02, H * 0.28, W * 0.76), matColdRing, [L * 0.72 + exp * 0.25, -H * 0.24, 0])
      }
      // Quick-open inspection manhole on front face
      addBoltedFlange([0, 0, W * 0.5 + 0.04], [Math.PI / 2, 0, 0], 0.14, 0.09, 0.025, 8, 0.04)

      // Internal vertical ND-steel tube matrix strictly enclosed inside casing
      const tGeo = new THREE.CylinderGeometry(0.017, 0.017, H * 0.96, 10)
      for (let ix = -3; ix <= 3; ix++) {
        for (let iz = -2; iz <= 2; iz++) {
          addMesh(tGeo, tubeMat, [(ix / 3) * L * 0.41, 0, (iz / 2) * W * 0.4])
        }
      }
      setStatusText(statusBadge || (lang === 'zh' ? 'ND 钢烟气预热器 · 工业 PBR 装配' : 'ND Steel Preheater · Industrial PBR'))
    }

    // ==================== 12. FINNED-TUBE COIL (With Real U-Bends, Bolted Flanges & Brushed Metal!) ====================
    else {
      const a = Number(geom.length_mm || 1200)
      const b = Number(geom.height_mm || 800)
      const rows = Math.min(8, Math.max(2, Number(geom.rows || 4)))
      const pitch = Number(geom.tube_pitch_mm || 50)
      const sc = 1.9 / Math.max(a, b, 600)
      const L = a * sc
      const H = b * sc
      const D = Math.max(0.24, rows * pitch * 0.92 * sc)

      const tubeMat = makeAlloyMat(geom.tube_material || '304')
      const finMat = makeAlloyMat(geom.fin_material || 'Copper', { shell: true, opacity: isXray ? 0.18 : 0.72 })
      const frameMat = makeAlloyMat(geom.frame_material || '20#')

      // High-density brushed fin stack
      const finCount = Math.min(30, Math.max(14, Math.round(L * 15)))
      const finGeo = new THREE.BoxGeometry(0.008, H * 0.89, D * 0.84)
      for (let i = 0; i < finCount; i++) {
        addMesh(finGeo, finMat, [-L * 0.45 + (L * 0.9 * i) / Math.max(1, finCount - 1), 0, 0])
      }

      // Tube bundle + Right-side 180-deg U-Return Bends (instant visual realism!)
      const tCount = Math.min(11, Math.max(4, Math.floor(b / Math.max(25, pitch))))
      const tRad = Math.max(0.013, Number(geom.tube_od_mm || 21.3) * 0.5 * sc)
      const tubeGeo = new THREE.CylinderGeometry(tRad, tRad, L + 0.08, 14)
      tubeGeo.rotateZ(Math.PI / 2)
      for (let r = 0; r < rows; r++) {
        const zPos = -D * 0.33 + (rows > 1 ? (r / (rows - 1)) * D * 0.66 : D * 0.33)
        for (let t = 0; t < tCount; t++) {
          const yPos = -H * 0.39 + (tCount > 1 ? (t / (tCount - 1)) * H * 0.78 : 0)
          addMesh(tubeGeo, tubeMat, [0, yPos, zPos])
          if (t % 2 === 0 && t + 1 < tCount) {
            const yNext = -H * 0.39 + ((t + 1) / (tCount - 1)) * H * 0.78
            const bendR = Math.abs(yNext - yPos) * 0.5
            const uGeo = new THREE.TorusGeometry(bendR, tRad, 8, 14, Math.PI)
            addMesh(uGeo, tubeMat, [L * 0.5 + 0.04, (yPos + yNext) * 0.5, zPos], [0, 0, -Math.PI / 2])
          }
        }
      }

      // Flanged Sheet-Metal Casing with Bolt Mounting Holes
      const ft = 0.042
      addMesh(new THREE.BoxGeometry(L + 0.14, ft, D + 0.09), frameMat, [0, H * 0.5 + ft * 0.5 + exp * 0.4, 0], [0, 0, 0], true)
      addMesh(new THREE.BoxGeometry(L + 0.14, ft, D + 0.09), frameMat, [0, -(H * 0.5 + ft * 0.5 + exp * 0.4), 0], [0, 0, 0], true)
      addMesh(new THREE.BoxGeometry(0.055, H + ft * 2, D + 0.09), matMachined, [-L * 0.5 - 0.03 - exp * 0.3, 0, 0], [0, 0, 0], true)
      addMesh(new THREE.BoxGeometry(0.055, H + ft * 2, D + 0.09), matMachined, [L * 0.5 + 0.03 + exp * 0.3, 0, 0], [0, 0, 0], true)

      // Vertical Header Collector + 2 Real Bolted Flanges (with Hex Bolts + Gasket + Hot/Cold Rings)
      const hdrX = -L * 0.5 - 0.12 - exp * 0.45
      addMesh(new THREE.CylinderGeometry(0.068, 0.068, H * 0.88, 22), tubeMat, [hdrX, 0, 0], [0, 0, 0], true)
      const flR = Math.min(0.16, Math.max(0.095, Number(geom.flange_od_mm || 165) * 0.5 * sc))
      addBoltedFlange([hdrX - 0.17, H * 0.28, 0], [0, 0, Math.PI / 2], flR, flR * 0.46, 0.03, 8, 0.14, matHotRing)
      addBoltedFlange([hdrX - 0.17, -H * 0.28, 0], [0, 0, Math.PI / 2], flR, flR * 0.46, 0.03, 8, 0.14, matColdRing)

      setStatusText(statusBadge || (lang === 'zh' ? '翅片管盘管 · 拉丝金属工业 PBR 装配' : 'Finned-Tube Coil · Brushed-Metal PBR'))
    }
  }, [geom, viewMode, showEdges, showFlow, theme, selectedGlb, lang, statusBadge, onSelectGlb])

  const setCameraPreset = (preset: 'iso' | 'front' | 'top' | 'side') => {
    const ctx = ctxRef.current
    if (!ctx) return
    if (preset === 'iso') ctx.camera.position.set(2.45, 1.52, 2.75)
    else if (preset === 'front') ctx.camera.position.set(0, 0.12, 3.25)
    else if (preset === 'top') ctx.camera.position.set(0, 3.55, 0.01)
    else ctx.camera.position.set(3.45, 0.15, 0)
    ctx.controls.target.set(0, 0, 0)
    ctx.controls.update()
  }

  return (
    <div className="relative flex flex-col overflow-hidden rounded-xl border border-border bg-card shadow-sm">
      <div className={`relative w-full ${heightClass}`}>
        <canvas
          ref={canvasRef}
          id="threeStage"
          className="block h-full w-full cursor-grab active:cursor-grabbing"
          aria-label="Interactive 3D Heat Exchanger Studio"
        />

        {/* Top-Left Studio Status Pill */}
        <div className="pointer-events-none absolute top-3 left-3 flex max-w-[44%] flex-wrap items-center gap-2 sm:max-w-[58%]">
          <Badge
            id="stageStatus"
            variant="secondary"
            className="pointer-events-auto max-w-full truncate border border-border/80 bg-background/80 px-2.5 py-1 text-xs font-medium backdrop-blur-md"
          >
            <Box className="mr-1.5 h-3.5 w-3.5 shrink-0 text-primary" />
            <span className="truncate">{statusText}</span>
          </Badge>
          {topRightExtras}
        </div>

        {/* Top-Right Interactive CAD ViewCube */}
        <div className="absolute top-3 right-3 flex items-center gap-0.5 sm:gap-1 rounded-lg border border-border/80 bg-background/80 p-1 backdrop-blur-md">
          <Compass className="mx-0.5 hidden h-3.5 w-3.5 text-muted-foreground sm:block" />
          {(['iso', 'front', 'side', 'top'] as const).map((vp) => (
            <button
              key={vp}
              type="button"
              onClick={() => setCameraPreset(vp)}
              className="rounded-md px-1.5 py-0.5 text-[10px] sm:px-2 sm:text-[11px] font-semibold uppercase tracking-wide text-muted-foreground transition hover:bg-accent hover:text-foreground"
            >
              {vp}
            </button>
          ))}
        </div>

        {/* Floating Frosted-Glass Bottom Control Dock */}
        <div className="absolute right-3 bottom-3 left-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1 rounded-xl border border-border/80 bg-background/85 p-1 shadow-lg backdrop-blur-md">
            <Button id="btnViewSolid" size="sm" variant={viewMode === 'solid' ? 'default' : 'ghost'} className="h-7 gap-1.5 px-2.5 text-xs" onClick={() => setViewMode('solid')}>
              <Box className="h-3.5 w-3.5" />
              {lang === 'zh' ? '实景材质' : 'Solid PBR'}
            </Button>
            <Button id="btnViewXray" size="sm" variant={viewMode === 'xray' ? 'default' : 'ghost'} className="h-7 gap-1.5 px-2.5 text-xs" onClick={() => setViewMode('xray')}>
              <Eye className="h-3.5 w-3.5" />
              {lang === 'zh' ? '透视内芯' : 'X-Ray'}
            </Button>
            <Button id="btnViewExplode" size="sm" variant={viewMode === 'explode' ? 'default' : 'ghost'} className="h-7 gap-1.5 px-2.5 text-xs" onClick={() => setViewMode((m) => (m === 'explode' ? 'solid' : 'explode'))}>
              <Expand className="h-3.5 w-3.5" />
              {lang === 'zh' ? '爆炸拆芯' : 'Exploded'}
            </Button>
            <Button id="btnViewSection" size="sm" variant={viewMode === 'section' ? 'default' : 'ghost'} className="h-7 gap-1.5 px-2.5 text-xs" onClick={() => setViewMode((m) => (m === 'section' ? 'solid' : 'section'))}>
              <Scissors className="h-3.5 w-3.5" />
              {lang === 'zh' ? '剖切' : 'Section'}
            </Button>
            <Button size="sm" variant={showFlow ? 'secondary' : 'ghost'} className="h-7 gap-1 px-2 text-xs" onClick={() => setShowFlow((v) => !v)} title="Hot/Cold Flow Indicators">
              <Flame className="h-3.5 w-3.5 text-orange-500" />
              {lang === 'zh' ? '冷热色标' : 'Flow'}
            </Button>
            <Button size="sm" variant={showEdges ? 'secondary' : 'ghost'} className="h-7 gap-1 px-2 text-xs" onClick={() => setShowEdges((v) => !v)} title="CAD Edge Wireframe">
              <Layers className="h-3.5 w-3.5" />
              {lang === 'zh' ? '边线' : 'Edges'}
            </Button>
            <Button
              id="btnViewIso"
              size="sm"
              variant="ghost"
              className="h-7 px-2 text-xs"
              onClick={() => {
                setViewMode('solid')
                setCameraPreset('iso')
              }}
              title="Reset View"
            >
              <RotateCcw className="h-3.5 w-3.5" />
            </Button>
          </div>

          {glbOptions.length > 0 && onSelectGlb && (
            <select
              id="glbAssetSelect"
              value={selectedGlb}
              onChange={(e) => onSelectGlb(e.target.value)}
              aria-label="3D Asset Model"
              className="h-9 rounded-xl border border-border/80 bg-background/85 px-3 text-xs font-medium text-foreground shadow-lg backdrop-blur-md focus:outline-none focus:ring-2 focus:ring-ring"
            >
              <option value="parametric">{lang === 'zh' ? '12大机型实时写实 3D' : 'Live 12-Type PBR Assembly'}</option>
              {glbOptions.map((o) => (
                <option key={o.path} value={o.path}>
                  {o.label}
                </option>
              ))}
            </select>
          )}
        </div>
      </div>

      {/* Section Cut Plane Slider */}
      <div
        id="sectionCutBar"
        className={`items-center gap-3 border-t border-border bg-muted/40 px-4 py-2 text-xs ${viewMode === 'section' ? 'active flex' : 'hidden'}`}
      >
        <span className="font-medium text-muted-foreground">{lang === 'zh' ? '动态剖切平面：' : 'Section Cut Plane:'}</span>
        <input
          id="sectionCutSlider"
          type="range"
          min={0}
          max={100}
          value={sectionPct}
          onChange={(e) => setSectionPct(Number(e.target.value))}
          className="h-1.5 flex-1 cursor-pointer accent-primary"
        />
        <span id="sectionCutVal" className="tabular w-10 text-right font-mono font-semibold">
          {sectionPct}%
        </span>
      </div>
    </div>
  )
}
