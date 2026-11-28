import React from 'react'

function OverdriveBar({ value, alignRight }) {
  const charged = value >= 100
  return (
    <div className="od-wrap">
      <span className="mono-label" style={alignRight ? { textAlign: 'right' } : {}}>
        OVERDRIVE {charged ? '// MAX' : Math.floor(value) + '%'}
      </span>
      <div className={'od-track' + (charged ? ' od-charged' : '')}>
        <div className="od-fill" style={{ width: Math.min(100, value) + '%' }} />
      </div>
    </div>
  )
}

export default function HUD({ pName, pArch, pHp, pGhost, pOd, bName, bArch, bHp, bGhost, bOd, timeLeft, combo }) {
  const hpP = Math.max(0, pHp)
  const hpB = Math.max(0, bHp)
  return (
    <div className="hud">
      <div className="hud-side">
        <div className="hud-name-row">
          <span className="hud-name">{pName}</span>
          <span className="hud-arch">{pArch} // ALPHA</span>
          <span className="hud-hpnum">{Math.ceil(hpP)}</span>
        </div>
        <div className="hp-track">
          <div className={'hp-fill' + (hpP <= 30 ? ' low' : '')} style={{ width: hpP + '%' }} />
          <div className="hp-ghost" style={{ width: Math.max(0, pGhost) + '%' }} />
        </div>
        <OverdriveBar value={pOd} />
      </div>

      <div className="hud-center">
        <div className={'round-timer' + (timeLeft <= 10 ? ' low' : '')}>{timeLeft}</div>
        <div className="combo">
          {combo > 1 ? <span>{combo}x <small>COMBO</small></span> : <small>&nbsp;</small>}
        </div>
      </div>

      <div className="hud-side right">
        <div className="hud-name-row">
          <span className="hud-hpnum">{Math.ceil(hpB)}</span>
          <span className="hud-arch">BRAVO // {bArch}</span>
          <span className="hud-name">{bName}</span>
        </div>
        <div className="hp-track">
          <div className={'hp-fill' + (hpB <= 30 ? ' low' : '')} style={{ width: hpB + '%' }} />
          <div className="hp-ghost" style={{ width: Math.max(0, bGhost) + '%' }} />
        </div>
        <OverdriveBar value={bOd} alignRight />
      </div>
    </div>
  )
}
