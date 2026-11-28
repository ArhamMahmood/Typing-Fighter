import React, { useEffect, useState } from 'react'

export default function TopBar({ nickname, setNickname, muted, setMuted }) {
  const [ping, setPing] = useState(14)
  useEffect(() => {
    const t = setInterval(() => setPing(9 + Math.floor(Math.random() * 16)), 2000)
    return () => clearInterval(t)
  }, [])
  return (
    <header className="topbar">
      <div>
        <div className="wordmark">TYPING <b>FIGHTER</b></div>
        <div className="wordmark-sub">VER 0.9 // BUILD ARCADE-02</div>
      </div>
      <div className="nick-wrap">
        <span className="mono-label">CALLSIGN</span>
        <input
          className="nick-input"
          value={nickname}
          maxLength={12}
          spellCheck="false"
          onChange={e => setNickname(e.target.value.toUpperCase())}
        />
      </div>
      <div className="top-right">
        <div className="ping"><span className="ping-dot" />SYS.PING // {ping}MS</div>
        <button className="icon-btn" onClick={() => setMuted(!muted)}>
          {muted ? 'SOUND: OFF' : 'SOUND: ON'}
        </button>
      </div>
    </header>
  )
}
