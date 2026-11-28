// Zero-asset Web Audio synth: mechanical key clicks, impact thuds, parry pings.
// Everything is synthesized — no audio files. Muted by default.

let ctx = null
let muted = true

export function setMutedGlobal(m) { muted = m }

function ac() {
  if (!ctx) {
    const AC = window.AudioContext || window.webkitAudioContext
    if (!AC) return null
    ctx = new AC()
  }
  if (ctx.state === 'suspended') ctx.resume()
  return ctx
}

function tone(freq, dur, type, vol, slideTo) {
  if (muted) return
  const c = ac()
  if (!c) return
  const o = c.createOscillator()
  const g = c.createGain()
  o.type = type || 'square'
  o.frequency.setValueAtTime(freq, c.currentTime)
  if (slideTo) o.frequency.exponentialRampToValueAtTime(slideTo, c.currentTime + dur)
  g.gain.setValueAtTime(vol || 0.05, c.currentTime)
  g.gain.exponentialRampToValueAtTime(0.0001, c.currentTime + dur)
  o.connect(g)
  g.connect(c.destination)
  o.start()
  o.stop(c.currentTime + dur)
}

export const keyClick    = () => tone(1900, 0.035, 'square', 0.03)
export const typeError   = () => tone(140, 0.09, 'sawtooth', 0.045)
export const hitThud     = () => { tone(90, 0.18, 'sine', 0.13); tone(55, 0.22, 'triangle', 0.09) }
export const parryPing   = () => { tone(1200, 0.12, 'square', 0.045); tone(1800, 0.14, 'square', 0.035) }
export const overdriveSfx = () => tone(220, 0.35, 'sawtooth', 0.045, 880)
