import React from 'react'

export default function PostMatch({ result, you, foe, weakest, onRematch, onLobby }) {
  const cls = result === 'VICTORY' ? 'win' : result === 'DEFEAT' ? 'lose' : 'draw'
  const rows = [
    ['PEAK WPM',        you.peak,    foe.peak],
    ['AVG WPM',         you.avg,     foe.avg],
    ['ACCURACY %',      you.acc,     foe.acc],
    ['DMG DEALT',       you.dmg,     foe.dmg],
    ['DMG BLOCKED',     you.blocked, foe.blocked],
    ['LONGEST STREAK',  you.streak,  foe.streak]
  ]
  return (
    <div className="pm-overlay">
      <div className="pm-box clip">
        <div className={'pm-banner ' + cls}>{result}</div>
        <div className="pm-sub">
          MATCH REPORT // {you.name} VS {foe.name} // BOT LEVEL {foe.handicap}%
        </div>
        <table className="pm-table">
          <thead>
            <tr><th>STAT</th><th>{you.name} (YOU)</th><th>{foe.name}</th></tr>
          </thead>
          <tbody>
            {rows.map(r => (
              <tr key={r[0]}>
                <td className="mono-label">{r[0]}</td>
                <td className="num you">{r[1]}</td>
                <td className="num foe">{r[2]}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="weakest">
          <span className="weakest-label">WEAKEST KEYS</span>
          {weakest.length ? (
            weakest.map(k => <span key={k} className="weakest-key">{k}</span>)
          ) : (
            <span className="mono-label">FLAWLESS — NO KEY FAULTS LOGGED</span>
          )}
        </div>
        <div className="pm-btns">
          <button className="btn btn-volt" onClick={onRematch}>REMATCH ▸</button>
          <button className="btn" onClick={onLobby}>RETURN TO LOBBY</button>
        </div>
      </div>
    </div>
  )
}
