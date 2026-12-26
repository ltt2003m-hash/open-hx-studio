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
  Layers,
  RotateCcw,
  Scissors,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'

export type StudioViewMode = 'solid' | 'xray' | 'explode' | 'section'

export interface StudioGeomSpec {
  product: 'coil' | 'ael' | 'spiral' | 'preheater'
  // Coil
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
  // AEL
  di_mm?: number
  total_len_mm?: number
  use_bellows?: boolean
  n_baffles?: number
  mat_shell?: string
  mat_tube?: string
  // Spiral
  diameter_mm?: number
  width_mm?: number
  turns?: number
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

const PBR_5ALLOY: Record<string, { color: number; metalness: number; roughness: number }> = {
  Copper: { color: 0xd97d54, metalness: 0.94, roughness: 0.2 },
  '紫铜': { color: 0xd97d54, metalness: 0.94, roughness: 0.2 },
  '304': { color: 0xcbd2db, metalness: 0.9, roughness: 0.24 },
  '316L': { color: 0xdce3ec, metalness: 0.92, roughness: 0.2 },
  '20#': { color: 0x525c6b, metalness: 0.72, roughness: 0.38 },
  '20#碳钢': { color: 0x525c6b, metalness: 0.72, roughness: 0.38 },
  '09CrCuSb': { color: 0x424d5c, metalness: 0.76, roughness: 0.36 },
  'ND钢': { color: 0x424d5c, metalness: 0.76, roughness: 0.36 },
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
  const [showEdges, setShowEdges] = useState<boolean>(true)
  const [statusText, setStatusText] = useState<string>(
    statusBadge || (lang === 'zh' ? '工作室级 PBR 实时装配' : 'Studio PBR Parametric Assembly')
  )

  const ctxRef = useRef<{
    renderer: THREE.WebGLRenderer
    scene: THREE.Scene
    camera: THREE.PerspectiveCamera
    controls: OrbitControls
    parametricGroup: THREE.Group
    glbGroup: THREE.Group
    grid: THREE.GridHelper
    floor: THREE.Mesh
    gltfLoader: GLTFLoader
    envRT: THREE.WebGLRenderTarget
    rafId: number
    resizeObs: ResizeObserver
  } | null>(null)

  // Initialize Three.js Studio with RoomEnvironment IBL reflections
  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const parent = canvas.parentElement
    const w = Math.max(300, parent?.clientWidth || 720)
    const h = Math.max(260, parent?.clientHeight || 440)

    const renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: true,
      alpha: false,
      powerPreference: 'high-performance',
    })
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
    renderer.setSize(w, h, false)
    renderer.toneMapping = THREE.ACESFilmicToneMapping
    renderer.toneMappingExposure = 1.12
    renderer.shadowMap.enabled = true
    renderer.shadowMap.type = THREE.PCFSoftShadowMap

    const scene = new THREE.Scene()
    const pmrem = new THREE.PMREMGenerator(renderer)
    const envRT = pmrem.fromScene(new RoomEnvironment(), 0.04)
    scene.environment = envRT.texture
    pmrem.dispose()

    const camera = new THREE.PerspectiveCamera(36, w / h, 0.05, 80)
    camera.position.set(2.35, 1.48, 2.55)

    const controls = new OrbitControls(camera, canvas)
    controls.enableDamping = true
    controls.dampingFactor = 0.06
    controls.minDistance = 0.65
    controls.maxDistance = 12
    controls.target.set(0, 0, 0)

    // Key / Fill / Rim studio lighting complementing IBL
    const keyLight = new THREE.DirectionalLight(0xffffff, 1.4)
    keyLight.position.set(4.5, 6.2, 4.0)
    keyLight.castShadow = true
    keyLight.shadow.mapSize.set(1024, 1024)
    keyLight.shadow.bias = -0.0005
    scene.add(keyLight)

    const rimLight = new THREE.DirectionalLight(0x93c5fd, 0.75)
    rimLight.position.set(-4.5, 3.2, -3.5)
    scene.add(rimLight)

    const floorGeo = new THREE.PlaneGeometry(14, 14)
    floorGeo.rotateX(-Math.PI / 2)
    const floorMat = new THREE.ShadowMaterial({ opacity: 0.24 })
    const floor = new THREE.Mesh(floorGeo, floorMat)
    floor.position.y = -0.78
    floor.receiveShadow = true
    scene.add(floor)

    const grid = new THREE.GridHelper(10, 28, 0x3b82f6, 0x27272a)
    grid.position.y = -0.779
    ;(grid.material as THREE.Material).transparent = true
    ;(grid.material as THREE.Material).opacity = 0.36
    scene.add(grid)

    const parametricGroup = new THREE.Group()
    const glbGroup = new THREE.Group()
    glbGroup.visible = false
    scene.add(parametricGroup, glbGroup)

    const gltfLoader = new GLTFLoader()

    const resizeObs = new ResizeObserver(() => {
      if (!canvas.parentElement) return
      const nw = Math.max(240, canvas.parentElement.clientWidth)
      const nh = Math.max(240, canvas.parentElement.clientHeight)
      camera.aspect = nw / nh
      camera.updateProjectionMatrix()
      renderer.setSize(nw, nh, false)
    })
    if (parent) resizeObs.observe(parent)

    let rafId = 0
    const tick = () => {
      rafId = requestAnimationFrame(tick)
      controls.update()
      renderer.render(scene, camera)
    }
    tick()

    ctxRef.current = {
      renderer,
      scene,
      camera,
      controls,
      parametricGroup,
      glbGroup,
      grid,
      floor,
      gltfLoader,
      envRT,
      rafId,
      resizeObs,
    }

    return () => {
      cancelAnimationFrame(rafId)
      resizeObs.disconnect()
      disposeGroup(parametricGroup)
      disposeGroup(glbGroup)
      envRT.dispose()
      controls.dispose()
      renderer.dispose()
      ctxRef.current = null
    }
  }, [])

  // Sync studio background & grid color with Light / Dark theme
  useEffect(() => {
    const ctx = ctxRef.current
    if (!ctx) return
    const isDark = theme === 'dark'
    ctx.scene.background = new THREE.Color(isDark ? 0x0c0d11 : 0xf1f4f8)
    ctx.scene.fog = new THREE.Fog(isDark ? 0x0c0d11 : 0xf1f4f8, 8, 20)
    const floorMat = ctx.floor.material as THREE.ShadowMaterial
    floorMat.opacity = isDark ? 0.38 : 0.14
    const newGrid = new THREE.GridHelper(
      10,
      28,
      isDark ? 0x3b82f6 : 0x64748b,
      isDark ? 0x262933 : 0xcbd5e1
    )
    newGrid.position.y = -0.779
    ;(newGrid.material as THREE.Material).transparent = true
    ;(newGrid.material as THREE.Material).opacity = isDark ? 0.42 : 0.55
    ctx.scene.remove(ctx.grid)
    ctx.grid.geometry.dispose()
    ctx.scene.add(newGrid)
    ctx.grid = newGrid
  }, [theme])

  // Sync section cut clipping plane
  useEffect(() => {
    const ctx = ctxRef.current
    if (!ctx) return
    if (viewMode === 'section') {
      ctx.renderer.localClippingEnabled = true
      ctx.renderer.clippingPlanes = [new THREE.Plane(new THREE.Vector3(-1, 0, 0), (sectionPct / 100) * 1.35)]
    } else {
      ctx.renderer.localClippingEnabled = false
      ctx.renderer.clippingPlanes = []
    }
  }, [viewMode, sectionPct])

  // Rebuild parametric geometry or load GLB model
  useEffect(() => {
    const ctx = ctxRef.current
    if (!ctx) return

    if (selectedGlb && selectedGlb !== 'parametric') {
      ctx.parametricGroup.visible = false
      ctx.glbGroup.visible = true
      disposeGroup(ctx.glbGroup)
      setStatusText(lang === 'zh' ? '正在加载 3D GLB 模型...' : 'Loading 3D GLB Asset...')
      ctx.gltfLoader.load(
        selectedGlb,
        (gltf) => {
          const root = gltf.scene
          const box = new THREE.Box3().setFromObject(root)
          const size = box.getSize(new THREE.Vector3())
          const center = box.getCenter(new THREE.Vector3())
          const sc = 1.9 / Math.max(size.x, size.y, size.z, 0.001)
          root.scale.setScalar(sc)
          root.position.sub(center.multiplyScalar(sc))
          root.traverse((o) => {
            const m = o as THREE.Mesh
            if (m.isMesh) {
              m.castShadow = true
              m.receiveShadow = true
              if (viewMode === 'xray' && m.material && !Array.isArray(m.material)) {
                const mat = m.material as THREE.MeshStandardMaterial
                mat.transparent = true
                mat.opacity = 0.28
              }
            }
          })
          ctx.glbGroup.add(root)
          setStatusText(`GLB · ${selectedGlb.split('/').pop()}`)
        },
        undefined,
        () => {
          setStatusText(lang === 'zh' ? 'GLB 离线回退至参数化实体' : 'Fallback to Parametric Solid')
          onSelectGlb?.('parametric')
        }
      )
      return
    }

    ctx.glbGroup.visible = false
    ctx.parametricGroup.visible = true
    const g = ctx.parametricGroup
    disposeGroup(g)

    const isXray = viewMode === 'xray'
    const exp = viewMode === 'explode' ? 0.24 : 0.0
    const edgeColor = theme === 'dark' ? 0x94a3b8 : 0x334155

    const makePbr = (
      matKey: string | undefined,
      opts: { shell?: boolean; opacity?: number; transparent?: boolean; color?: number } = {}
    ) => {
      const base = PBR_5ALLOY[matKey || '304'] || PBR_5ALLOY['304']
      const shellXray = Boolean(opts.shell) && isXray
      return new THREE.MeshStandardMaterial({
        color: opts.color ?? base.color,
        metalness: shellXray ? 0.25 : base.metalness,
        roughness: shellXray ? 0.3 : base.roughness,
        envMapIntensity: 1.25,
        transparent: shellXray || Boolean(opts.transparent),
        opacity: shellXray ? 0.22 : (opts.opacity ?? 1.0),
        depthWrite: shellXray ? false : true,
      })
    }

    const addCadMesh = (
      geo: THREE.BufferGeometry,
      mat: THREE.Material,
      pos: [number, number, number] = [0, 0, 0],
      withEdge = false
    ) => {
      const mesh = new THREE.Mesh(geo, mat)
      mesh.position.set(...pos)
      mesh.castShadow = true
      mesh.receiveShadow = true
      if (withEdge && showEdges) {
        const edges = new THREE.LineSegments(
          new THREE.EdgesGeometry(geo, 28),
          new THREE.LineBasicMaterial({ color: edgeColor, transparent: true, opacity: isXray ? 0.55 : 0.28 })
        )
        mesh.add(edges)
      }
      g.add(mesh)
      return mesh
    }

    if (geom.product === 'ael') {
      const di = Number(geom.di_mm || 600)
      const totL = Number(geom.total_len_mm || 3600)
      const sc = 2.2 / Math.max(totL, di * 2.2, 800)
      const R = di * 0.5 * sc
      const L = totL * sc
      const shellMat = makePbr(geom.mat_shell || '304', { shell: true })
      const tubeMat = makePbr(geom.mat_tube || '316L')
      const accMat = makePbr(geom.mat_shell || '304')

      const shellGeo = new THREE.CylinderGeometry(R, R, L * 0.68, 40, 1, isXray)
      shellGeo.rotateZ(Math.PI / 2)
      addCadMesh(shellGeo, shellMat, [0, 0, 0], true)

      if (geom.use_bellows) {
        const belGeo = new THREE.CylinderGeometry(R * 1.07, R * 1.07, L * 0.06, 40)
        belGeo.rotateZ(Math.PI / 2)
        addCadMesh(belGeo, makePbr('316L'), [0, 0, 0], true)
      }

      const tsGeo = new THREE.CylinderGeometry(R * 1.14, R * 1.14, 0.042, 40)
      tsGeo.rotateZ(Math.PI / 2)
      addCadMesh(tsGeo, accMat, [-L * 0.34 - exp * 0.35, 0, 0], true)
      addCadMesh(tsGeo, accMat, [L * 0.34 + exp * 0.35, 0, 0], true)

      const chGeo = new THREE.CylinderGeometry(R, R, L * 0.14, 36)
      chGeo.rotateZ(Math.PI / 2)
      addCadMesh(chGeo, shellMat, [-L * 0.43 - exp * 0.85, 0, 0], true)
      addCadMesh(chGeo, shellMat, [L * 0.43 + exp * 0.85, 0, 0], true)

      const tRad = Math.max(0.012, Number(geom.tube_od_mm || 25) * 0.5 * sc)
      const tubeGeo = new THREE.CylinderGeometry(tRad, tRad, L * 0.68, 12)
      tubeGeo.rotateZ(Math.PI / 2)
      for (let ring = 0; ring < 3; ring++) {
        const rr = ring === 0 ? 0 : ring === 1 ? R * 0.42 : R * 0.72
        const cnt = ring === 0 ? 1 : ring === 1 ? 6 : 12
        for (let k = 0; k < cnt; k++) {
          const ang = (2 * Math.PI * k) / cnt
          addCadMesh(tubeGeo, tubeMat, [0, rr * Math.sin(ang), rr * Math.cos(ang)])
        }
      }

      const nBaf = Math.min(7, Math.max(3, Number(geom.n_baffles || 5)))
      const bafGeo = new THREE.CylinderGeometry(R * 0.94, R * 0.94, 0.014, 28, 1, false, 0, Math.PI * 1.55)
      bafGeo.rotateZ(Math.PI / 2)
      for (let i = 0; i < nBaf; i++) {
        const bm = addCadMesh(bafGeo, tubeMat, [-L * 0.25 + (L * 0.5 * i) / Math.max(1, nBaf - 1), 0, 0])
        if (i % 2 === 1) bm.rotation.x = Math.PI
      }

      const nozGeo = new THREE.CylinderGeometry(R * 0.18, R * 0.18, R * 0.52, 20)
      const flGeo = new THREE.CylinderGeometry(R * 0.32, R * 0.32, 0.026, 24)
      ;[
        [-L * 0.23, R + R * 0.22],
        [L * 0.23, -(R + R * 0.22)],
        [-L * 0.43 - exp * 0.85, R + R * 0.22],
        [-L * 0.43 - exp * 0.85, -(R + R * 0.22)],
      ].forEach(([nx, ny]) => {
        addCadMesh(nozGeo, accMat, [nx, ny, 0], true)
        addCadMesh(flGeo, accMat, [nx, ny + (ny > 0 ? R * 0.26 : -R * 0.26), 0], true)
      })

      const sadGeo = new THREE.BoxGeometry(R * 0.3, R * 0.44, R * 1.45)
      addCadMesh(sadGeo, makePbr('20#'), [-L * 0.2, -R - R * 0.22, 0], true)
      addCadMesh(sadGeo, makePbr('20#'), [L * 0.2, -R - R * 0.22, 0], true)
      setStatusText(statusBadge || (lang === 'zh' ? 'AEL 列管式 · 3D PBR 装配' : 'AEL Shell & Tube · 3D PBR'))
    } else if (geom.product === 'spiral') {
      const d = Number(geom.diameter_mm || 1000)
      const w = Number(geom.width_mm || 600)
      const sc = 1.65 / Math.max(d, w, 600)
      const R = d * 0.5 * sc
      const H = w * sc
      const bodyMat = makePbr(geom.mat_primary || '304', { shell: true })
      const coreMat = makePbr('316L')

      addCadMesh(new THREE.CylinderGeometry(R, R, H, 48, 1, isXray), bodyMat, [0, 0, 0], true)
      const covGeo = new THREE.CylinderGeometry(R * 1.07, R * 1.07, 0.045, 48)
      addCadMesh(covGeo, makePbr(geom.mat_primary || '304'), [0, H * 0.5 + 0.02 + exp * 0.65, 0], true)
      addCadMesh(covGeo, makePbr(geom.mat_primary || '304'), [0, -H * 0.5 - 0.02 - exp * 0.65, 0], true)

      for (let i = 1; i <= 5; i++) {
        const rr = R * (0.22 + i * 0.14)
        addCadMesh(new THREE.CylinderGeometry(rr, rr, H * 0.94, 36, 1, true), coreMat, [0, 0, 0])
      }
      const nozGeo = new THREE.CylinderGeometry(R * 0.13, R * 0.13, R * 0.6, 20)
      nozGeo.rotateZ(Math.PI / 2)
      addCadMesh(nozGeo, coreMat, [R + R * 0.22, H * 0.24, R * 0.45], true)
      addCadMesh(nozGeo, coreMat, [-(R + R * 0.22), -H * 0.24, -R * 0.45], true)
      setStatusText(statusBadge || (lang === 'zh' ? '螺旋板换热器 · 3D PBR 装配' : 'Spiral Plate HX · 3D PBR'))
    } else if (geom.product === 'preheater') {
      const pl = Number(geom.preheater_l || 1600)
      const pw = Number(geom.preheater_w || 1200)
      const ph = Number(geom.preheater_h || 1800)
      const sc = 1.45 / Math.max(pl, pw, ph, 800)
      const L = pl * sc
      const W = pw * sc
      const H = ph * sc
      const casingMat = makePbr(geom.mat_casing || 'ND钢', {
        shell: true,
        transparent: true,
        opacity: isXray ? 0.16 : 0.42,
      })
      const frameMat = makePbr(geom.mat_casing || 'ND钢')
      const tubeMat = makePbr(geom.mat_tube || 'ND钢')

      // Outer box casing + upper/lower tube sheets (strictly enclosing tube matrix)
      addCadMesh(new THREE.BoxGeometry(L, H, W), casingMat, [0, 0, 0], true)
      addCadMesh(new THREE.BoxGeometry(L * 1.04, 0.045, W * 1.04), frameMat, [0, H * 0.5, 0], true)
      addCadMesh(new THREE.BoxGeometry(L * 1.04, 0.045, W * 1.04), frameMat, [0, -H * 0.5, 0], true)

      // Top & bottom flue gas transition hoppers
      const hopGeo = new THREE.CylinderGeometry(Math.min(L, W) * 0.34, Math.min(L, W) * 0.64, H * 0.24, 4)
      hopGeo.rotateY(Math.PI / 4)
      addCadMesh(hopGeo, frameMat, [0, H * 0.62 + exp * 0.45, 0], true)
      const hopBot = hopGeo.clone()
      hopBot.rotateX(Math.PI)
      addCadMesh(hopBot, frameMat, [0, -(H * 0.62 + exp * 0.45), 0], true)

      // Side air inlet / outlet plenums
      addCadMesh(new THREE.BoxGeometry(L * 0.2, H * 0.32, W * 0.72), frameMat, [L * 0.6 + exp * 0.25, H * 0.24, 0], true)
      addCadMesh(new THREE.BoxGeometry(L * 0.2, H * 0.32, W * 0.72), frameMat, [L * 0.6 + exp * 0.25, -H * 0.24, 0], true)

      // Internal vertical ND-steel tube matrix strictly inside casing bounds (<= 0.41*L, <= 0.40*W)
      const tGeo = new THREE.CylinderGeometry(0.016, 0.016, H * 0.96, 10)
      for (let ix = -3; ix <= 3; ix++) {
        for (let iz = -2; iz <= 2; iz++) {
          addCadMesh(tGeo, tubeMat, [(ix / 3) * L * 0.41, 0, (iz / 2) * W * 0.4])
        }
      }
      setStatusText(statusBadge || (lang === 'zh' ? 'ND 钢烟气预热器 · 3D PBR 装配' : 'ND Steel Preheater · 3D PBR'))
    } else {
      // Finned-Tube Coil Assembly (OpenHX-Studio & Desktop Coil)
      const a = Number(geom.length_mm || 1200)
      const b = Number(geom.height_mm || 800)
      const rows = Math.min(8, Math.max(2, Number(geom.rows || 4)))
      const pitch = Number(geom.tube_pitch_mm || 50)
      const sc = 1.9 / Math.max(a, b, 600)
      const L = a * sc
      const H = b * sc
      const D = Math.max(0.22, rows * pitch * 0.9 * sc)

      const tubeMat = makePbr(geom.tube_material || '304')
      const finMat = makePbr(geom.fin_material || 'Copper', {
        shell: true,
        transparent: true,
        opacity: isXray ? 0.14 : 0.62,
      })
      const frameMat = makePbr(geom.frame_material || '20#', { shell: true })

      // Fin pack
      const finCount = Math.min(26, Math.max(12, Math.round(L * 14)))
      const finGeo = new THREE.BoxGeometry(0.008, H * 0.9, D * 0.86)
      for (let i = 0; i < finCount; i++) {
        addCadMesh(finGeo, finMat, [-L * 0.45 + (L * 0.9 * i) / Math.max(1, finCount - 1), 0, 0])
      }

      // Tube bundle
      const tCount = Math.min(11, Math.max(4, Math.floor(b / Math.max(25, pitch))))
      const tRad = Math.max(0.012, Number(geom.tube_od_mm || 21.3) * 0.5 * sc)
      const tubeGeo = new THREE.CylinderGeometry(tRad, tRad, L + 0.08, 14)
      tubeGeo.rotateZ(Math.PI / 2)
      for (let r = 0; r < rows; r++) {
        const zPos = -D * 0.34 + (rows > 1 ? (r / (rows - 1)) * D * 0.68 : D * 0.34)
        for (let t = 0; t < tCount; t++) {
          const yPos = -H * 0.4 + (tCount > 1 ? (t / (tCount - 1)) * H * 0.8 : H * 0.4)
          addCadMesh(tubeGeo, tubeMat, [0, yPos, zPos])
        }
      }

      // Top & bottom C-channel casing
      const chGeo = new THREE.BoxGeometry(L + 0.04, 0.036, D * 1.02)
      addCadMesh(chGeo, frameMat, [0, H * 0.48 + exp * 0.5, 0], true)
      addCadMesh(chGeo, frameMat, [0, -H * 0.48 - exp * 0.5, 0], true)

      // Left & right headers + side plates
      const hdrW = Math.max(0.075, D * 0.32)
      const hdrGeo = new THREE.BoxGeometry(hdrW, H * 0.96, D * 0.9)
      addCadMesh(hdrGeo, frameMat, [-L * 0.5 - hdrW * 0.5 - 0.01 - exp, 0, 0], true)
      addCadMesh(hdrGeo, frameMat, [L * 0.5 + hdrW * 0.5 + 0.01 + exp, 0, 0], true)

      // Bolted Flanges (Top & Bottom)
      const flR = Math.min(H * 0.22, Math.max(D * 0.26, (Number(geom.flange_od_mm || 220) * sc) / 2))
      const flThk = Math.max(0.022, Number(geom.flange_thk_mm || 20) * sc)
      const neckGeo = new THREE.CylinderGeometry(flR * 0.52, flR * 0.52, 0.14, 24)
      neckGeo.rotateZ(Math.PI / 2)
      const flGeo = new THREE.CylinderGeometry(flR, flR, flThk, 28)
      flGeo.rotateZ(Math.PI / 2)
      const flX = -L * 0.5 - hdrW - 0.08 - exp * 1.35
      addCadMesh(neckGeo, tubeMat, [flX + 0.06, H * 0.27, 0], true)
      addCadMesh(flGeo, tubeMat, [flX, H * 0.27, 0], true)
      addCadMesh(neckGeo, tubeMat, [flX + 0.06, -H * 0.27, 0], true)
      addCadMesh(flGeo, tubeMat, [flX, -H * 0.27, 0], true)

      setStatusText(statusBadge || (lang === 'zh' ? '翅片盘管 · 3D PBR 棚拍装配' : 'Finned-Tube Coil · Studio 3D PBR'))
    }
  }, [geom, viewMode, showEdges, theme, selectedGlb, lang, statusBadge, onSelectGlb])

  const setCameraPreset = (preset: 'iso' | 'front' | 'top' | 'side') => {
    const ctx = ctxRef.current
    if (!ctx) return
    if (preset === 'iso') ctx.camera.position.set(2.35, 1.48, 2.55)
    else if (preset === 'front') ctx.camera.position.set(0, 0.1, 3.2)
    else if (preset === 'top') ctx.camera.position.set(0, 3.5, 0.01)
    else ctx.camera.position.set(3.4, 0.15, 0)
    ctx.controls.target.set(0, 0, 0)
    ctx.controls.update()
  }

  return (
    <div className="relative flex flex-col overflow-hidden rounded-xl border border-border bg-card shadow-sm">
      {/* Studio Viewport Canvas */}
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

        {/* Top-Right Interactive CAD ViewCube Quick Views */}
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

        {/* Floating Frosted-Glass Bottom Control Dock (Shapr3D / Zoo CAD Style) */}
        <div className="absolute right-3 bottom-3 left-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1 rounded-xl border border-border/80 bg-background/85 p-1 shadow-lg backdrop-blur-md">
            <Button
              id="btnViewSolid"
              size="sm"
              variant={viewMode === 'solid' ? 'default' : 'ghost'}
              className="h-7 gap-1.5 px-2.5 text-xs"
              onClick={() => setViewMode('solid')}
            >
              <Box className="h-3.5 w-3.5" />
              {lang === 'zh' ? '实体' : 'Solid'}
            </Button>
            <Button
              id="btnViewXray"
              size="sm"
              variant={viewMode === 'xray' ? 'default' : 'ghost'}
              className="h-7 gap-1.5 px-2.5 text-xs"
              onClick={() => setViewMode('xray')}
            >
              <Eye className="h-3.5 w-3.5" />
              {lang === 'zh' ? '透视 X-Ray' : 'X-Ray'}
            </Button>
            <Button
              id="btnViewExplode"
              size="sm"
              variant={viewMode === 'explode' ? 'default' : 'ghost'}
              className="h-7 gap-1.5 px-2.5 text-xs"
              onClick={() => setViewMode((m) => (m === 'explode' ? 'solid' : 'explode'))}
            >
              <Expand className="h-3.5 w-3.5" />
              {lang === 'zh' ? '爆炸装配' : 'Exploded'}
            </Button>
            <Button
              id="btnViewSection"
              size="sm"
              variant={viewMode === 'section' ? 'default' : 'ghost'}
              className="h-7 gap-1.5 px-2.5 text-xs"
              onClick={() => setViewMode((m) => (m === 'section' ? 'solid' : 'section'))}
            >
              <Scissors className="h-3.5 w-3.5" />
              {lang === 'zh' ? '动态剖切' : 'Section Cut'}
            </Button>
            <Button
              size="sm"
              variant={showEdges ? 'secondary' : 'ghost'}
              className="h-7 gap-1 px-2 text-xs"
              onClick={() => setShowEdges((v) => !v)}
              title="CAD Edge Highlight"
            >
              <Layers className="h-3.5 w-3.5" />
              {lang === 'zh' ? '轮廓线' : 'Edges'}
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
              <option value="parametric">
                {lang === 'zh' ? '参数化实时 3D 装配体' : 'Parametric Live Assembly'}
              </option>
              {glbOptions.map((o) => (
                <option key={o.path} value={o.path}>
                  {o.label}
                </option>
              ))}
            </select>
          )}
        </div>
      </div>

      {/* Section Cut Interactive Plane Bar */}
      <div
        id="sectionCutBar"
        className={`flex items-center gap-3 border-t border-border bg-muted/40 px-4 py-2 text-xs ${
          viewMode === 'section' ? 'active flex' : 'hidden'
        }`}
      >
        <span className="font-semibold text-foreground">
          {lang === 'zh' ? 'X 轴动态剖切面' : 'Section Plane (X)'}
        </span>
        <input
          id="sectionCutSlider"
          type="range"
          min={-100}
          max={100}
          step={2}
          value={sectionPct}
          onChange={(e) => setSectionPct(Number(e.target.value))}
          className="h-1.5 flex-1 cursor-pointer accent-primary"
        />
        <span id="sectionCutVal" className="tabular w-10 text-right font-mono font-semibold text-primary">
          {sectionPct}%
        </span>
      </div>
    </div>
  )
}
