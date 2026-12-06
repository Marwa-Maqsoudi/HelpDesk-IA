import { useEffect, useState, type RefObject } from 'react'

export function useLandingScrollspy<Section extends string>(navbar: RefObject<HTMLElement | null>, sections: readonly Section[]) {
  const [active, setActive] = useState<Section | undefined>()

  useEffect(() => {
    const header = navbar.current
    const main = document.getElementById('content')
    if (!header || !main) return

    const targets = sections.flatMap((id) => {
      const node = document.getElementById(id)
      return node ? [{ id, node }] : []
    })
    let frame = 0

    function update() {
      frame = 0
      if (!header) return
      const edge = header.getBoundingClientRect().bottom
      const readingLine = edge + (window.innerHeight - edge) * 0.22
      const reached = targets.map(({ id, node }) => ({ id, node, ...measure(node) }))
        .filter(({ top }) => top <= readingLine)
      const nearest = reached.at(-1)
      if (!nearest) {
        setActive(undefined)
        return
      }

      const row = reached.filter(({ top }) => Math.abs(top - nearest.top) <= 3)
      const visible = row.filter(({ bottom }) => bottom > edge)
      const candidates = visible.length ? visible : row
      const focused = candidates.find(({ node }) => node.contains(document.activeElement))
      const anchor = candidates.find(({ id }) => window.location.hash === `#${id}`)
      setActive((focused ?? anchor ?? candidates[0]).id)
    }

    function schedule() {
      if (!frame) frame = window.requestAnimationFrame(update)
    }

    const observer = new ResizeObserver(schedule)
    observer.observe(header)
    observer.observe(main)
    targets.forEach(({ node }) => observer.observe(node))
    window.addEventListener('scroll', schedule, { passive: true })
    window.addEventListener('resize', schedule)
    window.addEventListener('hashchange', schedule)
    document.addEventListener('focusin', schedule)
    schedule()

    return () => {
      window.cancelAnimationFrame(frame)
      observer.disconnect()
      window.removeEventListener('scroll', schedule)
      window.removeEventListener('resize', schedule)
      window.removeEventListener('hashchange', schedule)
      document.removeEventListener('focusin', schedule)
    }
  }, [navbar, sections])

  return active
}

function measure(node: HTMLElement) {
  const { top, bottom } = node.getBoundingClientRect()
  return { top, bottom }
}
