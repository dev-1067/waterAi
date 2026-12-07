/* Small motion touches: a click ripple on buttons, and a cursor spotlight and tilt on cards.
   One set of listeners for the whole app; all of it stays off when the system asks for reduced motion. */
const reduce = window.matchMedia('(prefers-reduced-motion: reduce)')

document.addEventListener('pointerdown', (e) => {
  const button = e.target.closest?.('.btn, .demo-row button, .kind-grid button')
  if (!button || button.disabled || reduce.matches) return
  const box = button.getBoundingClientRect()
  const size = Math.max(box.width, box.height) * 2.2
  const ink = document.createElement('span')
  ink.className = 'fx-ink'
  ink.style.cssText = `width:${size}px;height:${size}px;left:${e.clientX - box.left - size / 2}px;top:${e.clientY - box.top - size / 2}px`
  button.appendChild(ink)
  setTimeout(() => ink.remove(), 650)
})

document.addEventListener('pointermove', (e) => {
  const card = e.target.closest?.('.spot')
  if (!card) return
  const box = card.getBoundingClientRect()
  const x = e.clientX - box.left, y = e.clientY - box.top
  card.style.setProperty('--mx', `${x}px`)
  card.style.setProperty('--my', `${y}px`)
  if (card.classList.contains('tilt') && !reduce.matches) {
    card.style.transitionDelay = '0ms'
    card.style.transform = `perspective(900px) rotateX(${(0.5 - y / box.height) * 5}deg) rotateY(${(x / box.width - 0.5) * 6}deg) translateY(-3px)`
  }
}, { passive: true })

document.addEventListener('pointerout', (e) => {
  const card = e.target.closest?.('.tilt')
  if (card && !card.contains(e.relatedTarget)) card.style.transform = ''
})
