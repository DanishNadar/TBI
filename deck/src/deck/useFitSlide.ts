import { useCallback, useEffect, useRef } from 'react'

// Shrinks a slide with CSS zoom when its content is taller than the viewport, so nothing scrolls under the control bar
export function useFitSlide(slideKey: string, step: number) {
  const ref = useRef<HTMLElement>(null)
  useEffect(() => {
    const el = ref.current
    if (el) el.style.zoom = '1'
  }, [slideKey])
  useEffect(() => {
    let raf = 0
    let until = performance.now() + 1600
    const fit = () => {
      const el = ref.current
      if (el) {
        const zoom = parseFloat(el.style.zoom || '1')
        const extra = el.scrollHeight - el.clientHeight
        if (extra > 1 && zoom > 0.78) el.style.zoom = String(Math.max(0.78, zoom * (el.clientHeight / el.scrollHeight) - 0.005))
      }
      if (performance.now() < until) raf = requestAnimationFrame(fit)
    }
    raf = requestAnimationFrame(fit)
    const onResize = () => { if (ref.current) ref.current.style.zoom = '1'; until = performance.now() + 600; cancelAnimationFrame(raf); raf = requestAnimationFrame(fit) }
    window.addEventListener('resize', onResize)
    return () => { cancelAnimationFrame(raf); window.removeEventListener('resize', onResize) }
  }, [slideKey, step])
  // the outgoing slide unmounts after the new one mounts, so ignore the null it reports
  return useCallback((node: HTMLElement | null) => { if (node) ref.current = node }, [])
}
