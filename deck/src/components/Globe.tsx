import { useEffect, useRef } from 'react'
import { useReducedMotion } from 'framer-motion'
import * as d3 from 'd3'
import { feature } from 'topojson-client'
import world from 'world-atlas/countries-110m.json'

// One reusable Earth renderer: Canvas 2D orthographic projection with atmosphere, graticule, borders, great-circle arcs, moving particles, and markers.
// Canvas keeps it to a single lightweight draw loop (no WebGL); the loop stops when the globe is off screen or the tab is hidden, and reduced motion removes spin, particles, and easing.

export type LngLat = [number, number]
export type GlobeArc = { from: LngLat; to: LngLat; weight?: number; color?: string }
export type GlobeMarker = { at: LngLat; r?: number; color?: string; label?: string; pulse?: boolean; hollow?: boolean }
export type GlobeLayers = { graticule?: number; borders?: number; arcs?: number; particles?: number; markers?: number; land?: number }
type Props = {
  center: LngLat
  scale?: number
  spin?: number
  arcs?: GlobeArc[]
  markers?: GlobeMarker[]
  highlight?: string[]
  layers?: GlobeLayers
  height?: number | string
  className?: string
  ariaLabel?: string
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const COUNTRIES = (feature(world as any, (world as any).objects.countries) as any).features as (GeoJSON.Feature & { properties: { name: string } })[]
const GRATICULE = d3.geoGraticule10()
const OCEAN_IN = '#0d2c47', OCEAN_OUT = '#071726', LAND = '#1c3d4f', LAND_HI = '#638775', LINE = 'rgba(99,183,216,', CYAN = '#63b7d8'

export function Globe({ center, scale = 1, spin = 0, arcs = [], markers = [], highlight = [], layers = {}, height = '100%', className, ariaLabel }: Props) {
  const wrap = useRef<HTMLDivElement>(null)
  const canvas = useRef<HTMLCanvasElement>(null)
  const reduce = useReducedMotion()
  const target = useRef({ center, scale, layers, arcs, markers, highlight, spin })
  useEffect(() => { target.current = { center, scale, layers, arcs, markers, highlight, spin } })
  const state = useRef({ lng: center[0], lat: center[1], scale, layers: { graticule: 0, borders: 0, arcs: 0, particles: 0, markers: 0, land: 0, ...layers } as Required<GlobeLayers>, t: 0, spinOffset: 0 })

  useEffect(() => {
    const cv = canvas.current!, box = wrap.current!
    const ctx = cv.getContext('2d')
    if (!ctx) return
    const dpr = Math.min(1.5, window.devicePixelRatio || 1)
    let w = 0, h = 0, raf = 0, last = performance.now(), visible = true
    const resize = () => {
      w = box.clientWidth; h = box.clientHeight
      cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr)
      cv.style.width = `${w}px`; cv.style.height = `${h}px`
    }
    resize()
    const ro = new ResizeObserver(() => resize())
    ro.observe(box)
    const io = new IntersectionObserver(([e]) => { visible = e.isIntersecting; if (visible && !raf) { last = performance.now(); raf = requestAnimationFrame(frame) } })
    io.observe(box)

    const projection = d3.geoOrthographic().clipAngle(90).precision(0.6)
    const path = d3.geoPath(projection, ctx)

    function lifted(p: LngLat, from: LngLat, to: LngLat, t: number, cx: number, cy: number) {
      const xy = projection(p)
      if (!xy) return null
      const span = d3.geoDistance(from, to)
      const lift = 1 + Math.min(0.28, span * 0.22) * Math.sin(Math.PI * t)
      return [cx + (xy[0] - cx) * lift, cy + (xy[1] - cy) * lift] as [number, number]
    }

    function draw(dt: number) {
      const s = state.current, tg = target.current
      const k = reduce ? 1 : Math.min(1, dt * 2.2)
      s.spinOffset += reduce ? 0 : (tg.spin * dt)
      const tgtLng = tg.center[0] + s.spinOffset
      s.lng += (tgtLng - s.lng) * k
      s.lat += (tg.center[1] - s.lat) * k
      s.scale += (tg.scale - s.scale) * k
      for (const key of ['graticule', 'borders', 'arcs', 'particles', 'markers', 'land'] as const) {
        const want = tg.layers[key] ?? 1
        s.layers[key] += (want - s.layers[key]) * (reduce ? 1 : Math.min(1, dt * 3))
      }
      s.t += dt
      const L = s.layers
      const R0 = Math.min(w, h) * 0.46 * s.scale
      const cx = w / 2, cy = h / 2
      projection.rotate([-s.lng, -s.lat]).translate([cx, cy]).scale(R0)
      ctx!.setTransform(dpr, 0, 0, dpr, 0, 0)
      ctx!.clearRect(0, 0, w, h)
      // atmosphere glow beyond the rim
      const glow = ctx!.createRadialGradient(cx, cy, R0 * 0.96, cx, cy, R0 * 1.22)
      glow.addColorStop(0, 'rgba(99,183,216,0.28)'); glow.addColorStop(1, 'rgba(99,183,216,0)')
      ctx!.fillStyle = glow; ctx!.beginPath(); ctx!.arc(cx, cy, R0 * 1.22, 0, 2 * Math.PI); ctx!.fill()
      // ocean with a light source from the upper left
      const ocean = ctx!.createRadialGradient(cx - R0 * 0.35, cy - R0 * 0.4, R0 * 0.1, cx, cy, R0)
      ocean.addColorStop(0, OCEAN_IN); ocean.addColorStop(1, OCEAN_OUT)
      ctx!.fillStyle = ocean; ctx!.beginPath(); ctx!.arc(cx, cy, R0, 0, 2 * Math.PI); ctx!.fill()
      if (L.graticule > 0.01) {
        ctx!.beginPath(); path(GRATICULE); ctx!.strokeStyle = `${LINE}${0.14 * L.graticule})`; ctx!.lineWidth = 0.6; ctx!.stroke()
      }
      if (L.land > 0.01) {
        ctx!.globalAlpha = L.land
        for (const f of COUNTRIES) {
          ctx!.beginPath(); path(f)
          ctx!.fillStyle = tg.highlight.includes(f.properties.name) ? LAND_HI : LAND
          ctx!.fill()
        }
        ctx!.globalAlpha = 1
      }
      if (L.borders > 0.01) {
        ctx!.beginPath(); for (const f of COUNTRIES) path(f)
        ctx!.strokeStyle = `${LINE}${0.42 * L.borders})`; ctx!.lineWidth = 0.5; ctx!.stroke()
        for (const f of COUNTRIES) if (tg.highlight.includes(f.properties.name)) {
          ctx!.beginPath(); path(f); ctx!.strokeStyle = `rgba(226,112,58,${0.9 * L.borders})`; ctx!.lineWidth = 1.2; ctx!.stroke()
        }
      }
      const centerLL: LngLat = [s.lng, s.lat]
      if (L.arcs > 0.01) {
        tg.arcs.forEach((a, i) => {
          const interp = d3.geoInterpolate(a.from, a.to)
          const n = 40, upto = Math.max(0, Math.min(1, L.arcs * 1.4 - (i % 12) * 0.03))
          ctx!.beginPath()
          let started = false
          for (let j = 0; j <= n * upto; j++) {
            const t = j / n, p = interp(t) as LngLat
            if (d3.geoDistance(p, centerLL) > Math.PI / 2) { started = false; continue }
            const xy = lifted(p, a.from, a.to, t, cx, cy)
            if (!xy) continue
            if (!started) { ctx!.moveTo(xy[0], xy[1]); started = true } else ctx!.lineTo(xy[0], xy[1])
          }
          ctx!.strokeStyle = a.color ?? `rgba(226,112,58,${0.25 + 0.5 * (a.weight ?? 0.5)})`
          ctx!.lineWidth = 0.6 + 2.2 * (a.weight ?? 0.5)
          ctx!.stroke()
          if (L.particles > 0.01 && !reduce) {
            const speed = 0.18 + 0.12 * ((i * 37) % 7) / 7
            const t = (s.t * speed + i * 0.137) % 1
            const p = interp(t) as LngLat
            if (d3.geoDistance(p, centerLL) <= Math.PI / 2) {
              const xy = lifted(p, a.from, a.to, t, cx, cy)
              if (xy) { ctx!.beginPath(); ctx!.arc(xy[0], xy[1], 1.6 + 1.6 * (a.weight ?? 0.5), 0, 2 * Math.PI); ctx!.fillStyle = `rgba(255,214,190,${0.9 * L.particles})`; ctx!.fill() }
            }
          }
        })
      }
      if (L.markers > 0.01) {
        for (const m of tg.markers) {
          if (d3.geoDistance(m.at, centerLL) > Math.PI / 2) continue
          const xy = projection(m.at); if (!xy) continue
          const r = (m.r ?? 4) * Math.max(0.7, s.scale)
          if (m.pulse && !reduce) {
            const ph = (s.t * 0.6) % 1
            ctx!.beginPath(); ctx!.arc(xy[0], xy[1], r + ph * 18, 0, 2 * Math.PI)
            ctx!.strokeStyle = `rgba(226,112,58,${(1 - ph) * 0.8 * L.markers})`; ctx!.lineWidth = 1.4; ctx!.stroke()
          }
          ctx!.beginPath(); ctx!.arc(xy[0], xy[1], r, 0, 2 * Math.PI)
          ctx!.globalAlpha = L.markers
          if (m.hollow) { ctx!.setLineDash([2, 2]); ctx!.strokeStyle = m.color ?? CYAN; ctx!.lineWidth = 1.6; ctx!.stroke(); ctx!.setLineDash([]) }
          else { ctx!.fillStyle = m.color ?? CYAN; ctx!.fill(); ctx!.strokeStyle = 'rgba(7,23,38,0.9)'; ctx!.lineWidth = 1; ctx!.stroke() }
          if (m.label) {
            ctx!.font = '600 12px "Inter Variable", system-ui, sans-serif'; ctx!.lineWidth = 3.5; ctx!.strokeStyle = 'rgba(7,23,38,0.85)'
            const tw = ctx!.measureText(m.label).width
            const lx = xy[0] + r + 5 + tw > w - 4 ? xy[0] - r - 5 - tw : xy[0] + r + 5
            const box = wrap.current?.getBoundingClientRect()
            // skip labels that would sit under the deck's bottom bar or be clipped by the canvas edge
            const clear = xy[1] > 14 && xy[1] < h - 6 && lx > 2 && (!box || box.top + xy[1] < window.innerHeight - 72)
            if (clear) { ctx!.strokeText(m.label, lx, xy[1] + 4); ctx!.fillStyle = '#eef0f4'; ctx!.fillText(m.label, lx, xy[1] + 4) }
          }
          ctx!.globalAlpha = 1
        }
      }
      // rim light
      ctx!.beginPath(); ctx!.arc(cx, cy, R0, 0, 2 * Math.PI); ctx!.strokeStyle = 'rgba(99,183,216,0.55)'; ctx!.lineWidth = 1; ctx!.stroke()
      const shade = ctx!.createRadialGradient(cx - R0 * 0.3, cy - R0 * 0.35, R0 * 0.5, cx, cy, R0 * 1.02)
      shade.addColorStop(0, 'rgba(0,0,0,0)'); shade.addColorStop(1, 'rgba(3,10,18,0.55)')
      ctx!.fillStyle = shade; ctx!.beginPath(); ctx!.arc(cx, cy, R0, 0, 2 * Math.PI); ctx!.fill()
    }
    function frame(now: number) {
      raf = 0
      const dt = Math.min(0.05, (now - last) / 1000); last = now
      draw(dt)
      if (visible && document.visibilityState === 'visible') raf = requestAnimationFrame(frame)
    }
    const onVis = () => { if (document.visibilityState === 'visible' && !raf) { last = performance.now(); raf = requestAnimationFrame(frame) } }
    document.addEventListener('visibilitychange', onVis)
    raf = requestAnimationFrame(frame)
    return () => { cancelAnimationFrame(raf); ro.disconnect(); io.disconnect(); document.removeEventListener('visibilitychange', onVis) }
  }, [reduce])

  return (
    <div ref={wrap} className={className} style={{ position: 'relative', width: '100%', height }} role="img" aria-label={ariaLabel ?? 'Globe'}>
      <canvas ref={canvas} style={{ display: 'block' }} />
    </div>
  )
}

