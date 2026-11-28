import React from 'react'

function Fighter({ side, name, hit, charging, shield, voltAccent }) {
  return (
    <div className={'fighter ' + side + (hit ? ' hit' : '') + (charging ? ' charging' : '')}>
      {shield && <div className="barrier" />}
      <div className="f-head" />
      <div className="f-accent" style={voltAccent ? {} : { background: 'var(--steel)' }} />
      <div className="f-torso" />
      <div className="f-arm f-arm-l" />
      <div className="f-arm f-arm-r" />
      <div className="f-leg f-leg-l" />
      <div className="f-leg f-leg-r" />
      <div className="f-name">{name}</div>
    </div>
  )
}

export default function Stage({ pName, bName, pHit, bHit, bCharging, pShield, bShield, floaters }) {
  return (
    <div className="stage">
      <div className="stage-label" style={{ left: 16 }}>STAGE // TERMINAL_GRID_07</div>
      <div className="stage-label" style={{ right: 16 }}>CAM.01 // LOCKED</div>
      <div className="ground" />
      <div className="stage-floor" />
      <Fighter side="left" name={pName} hit={pHit} shield={pShield} voltAccent />
      <Fighter side="right" name={bName} hit={bHit} charging={bCharging} shield={bShield} voltAccent={false} />
      {floaters.map(f => (
        <span key={f.id} className={'floater ' + f.kind} style={{ left: f.x + '%', bottom: f.y + 'px' }}>
          {f.text}
        </span>
      ))}
    </div>
  )
}
