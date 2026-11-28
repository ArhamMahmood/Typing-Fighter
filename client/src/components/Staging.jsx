import React from 'react'
import { BOT_ROSTER } from '../words.js'

export default function Staging({ cfg, setCfg, onStart, onBack }) {
  const [ready, setReady] = React.useState(false)
  const [copied, setCopied] = React.useState(false)
  const size = cfg.teamSize || 1

  const alpha = Array.from({ length: size }, (_, i) =>
    i === 0 ? { name: cfg.nickname, arch: cfg.archetype.toUpperCase(), you: true } : null
  )
  const bots = cfg.opponents && cfg.opponents.length ? cfg.opponents : BOT_ROSTER.slice(0, size)
  const bravo = cfg.demo ? bots : Array.from({ length: size }, () => null)

  const copy = () => {
    if (navigator.clipboard && cfg.roomCode) navigator.clipboard.writeText(cfg.roomCode)
    setCopied(true)
    setTimeout(() => setCopied(false), 1200)
  }
  const setH = d => setCfg(c => ({ ...c, handicap: Math.min(160, Math.max(40, (c.handicap || 100) + d)) }))

  return (
    <main className="staging">
      <div className="staging-head">
        <button className="btn" onClick={onBack}>◂ BACK</button>
        <div className="mono-label">STAGING ROOM // {cfg.mode.toUpperCase()} // {size}V{size}</div>
        <div style={{ marginLeft: 'auto', display: 'flex', gap: 10, alignItems: 'center' }}>
          <span className="mono-label">INVITE CODE</span>
          <span className="room-code">{cfg.roomCode || '----'}</span>
          <button className="btn" onClick={copy}>{copied ? 'COPIED ✓' : 'COPY'}</button>
        </div>
      </div>

      <div className="teams">
        <div className="team-col alpha clip">
          <div className="team-title">TEAM ALPHA</div>
          {alpha.map((p, i) => p ? (
            <div className="slot-card" key={i}>
              <div>
                <div className="slot-name">{p.name}</div>
                <div className="slot-arch">{p.arch} // HOST</div>
              </div>
              <span className="slot-ready on">READY</span>
            </div>
          ) : (
            <div className="slot-card slot-empty" key={i}>AWAITING CONNECTION… // OPEN SLOT</div>
          ))}
        </div>
        <div className="vs">VS</div>
        <div className="team-col bravo clip">
          <div className="team-title">TEAM BRAVO</div>
          {bravo.map((p, i) => p ? (
            <div className="slot-card" key={i}>
              <div>
                <div className="slot-name">{p.name}</div>
                <div className="slot-arch">{p.arch}</div>
              </div>
              <span className="slot-ready on">READY</span>
            </div>
          ) : (
            <div className="slot-card slot-empty" key={i}>AWAITING CONNECTION… // SHARE THE CODE</div>
          ))}
        </div>
      </div>

      <div className="staging-foot">
        <div className="toggle-row">
          <span className="mono-label">BOT SIMULATION</span>
          <div className={'switch' + (cfg.demo ? ' on' : '')} onClick={() => setCfg(c => ({ ...c, demo: !c.demo }))} />
          <span className="mono-label" style={{ color: cfg.demo ? 'var(--volt)' : 'var(--steel)' }}>
            {cfg.demo ? 'STAND-IN BOTS' : 'LIVE SOCKET'}
          </span>
        </div>
        <div className="toggle-row">
          <span className="mono-label">WPM EQUALIZER</span>
          <div className="handicap">
            <button onClick={() => setH(-10)}>−</button>
            <span className="handicap-val">{cfg.handicap || 100}%</span>
            <button onClick={() => setH(10)}>+</button>
          </div>
          <span className="mono-label">BOT LEVEL</span>
        </div>
        <div style={{ marginLeft: 'auto', display: 'flex', gap: 8 }}>
          <button className={'btn' + (ready ? ' btn-volt' : '')} onClick={() => setReady(!ready)}>
            {ready ? 'READY ✓' : 'READY UP'}
          </button>
          <button className="btn" disabled={!ready} onClick={onStart}>
            START MATCH ▸
          </button>
        </div>
      </div>
    </main>
  )
}
