import { useEffect, useRef } from 'react'

// Soft spotlight that follows the mouse so viewers of a recording can see where the presenter is pointing
export function PointerGlow({ on }: { on: boolean }) {
  const glow = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!on) return
    let raf = 0, idle = 0
    const move = (e: PointerEvent) => {
      if (e.pointerType === 'touch') return
      cancelAnimationFrame(raf)
      raf = requestAnimationFrame(() => {
        const el = glow.current
        if (!el) return
        el.style.transform = `translate3d(${e.clientX}px, ${e.clientY}px, 0)`
        el.style.opacity = '1'
        clearTimeout(idle)
        idle = window.setTimeout(() => { el.style.opacity = '0.35' }, 2500)
      })
    }
    const leave = () => { if (glow.current) glow.current.style.opacity = '0' }
    window.addEventListener('pointermove', move)
    document.addEventListener('pointerleave', leave)
    return () => { window.removeEventListener('pointermove', move); document.removeEventListener('pointerleave', leave); cancelAnimationFrame(raf); clearTimeout(idle) }
  }, [on])
  if (!on) return null
  return <div ref={glow} className="pointer-glow" aria-hidden />
}
