import React, { useState, useEffect, useRef, useCallback } from 'react'
import HUD from './HUD.jsx'
import Stage from './Stage.jsx'
import TypingDeck from './TypingDeck.jsx'
import PostMatch from './PostMatch.jsx'
import { newLanes, refreshLane, ARCH_INFO } from '../words.js'
import { keyClick, typeError, hitThud, parryPing, overdriveSfx } from '../audio.js'

export default function Arena({ cfg, onExit, onRematch }) {
  const arch = ARCH_INFO[cfg.archetype] || ARCH_INFO.striker
  const foe = (cfg.opponents && cfg.opponents[0]) || { name: 'V0ID-RUNNER', arch: 'NETRUNNER' }
  const practice = cfg.mode === 'practice'
  const handicap = cfg.handicap || 100

  // ---- demo / live toggle (bot stand-in vs real socket) ----
  const [demoLive, setDemoLive] = useState(!!cfg.demo)

  // ---- typing lanes ----
  const [lanes, setLanes] = useState(() => newLanes(arch.id))
  const [locked, setLocked] = useState(null)
  const [progress, setProgress] = useState(0)
  const [errorInfo, setErrorInfo] = useState({ lane: null, pos: -1 })
  const [shakeLane, setShakeLane] = useState(null)

  const lanesRef = useRef(lanes)
  lanesRef.current = lanes
  const lockedRef = useRef(null)
  const progressRef = useRef(0)
  const fireRef = useRef(() => {})
  const shieldRef = useRef(0)
  const odRef = useRef(0)
  const wsRef = useRef(null)

  // ---- combat state ----
  const [pHp, setPHp] = useState(100)
  const [pGhost, setPGhost] = useState(100)
  const [bHp, setBHp] = useState(100)
  const [bGhost, setBGhost] = useState(100)
  const [od, setOd] = useState(0)
  const [timeLeft, setTimeLeft] = useState(99)
  const [combo, setCombo] = useState(0)
  const [wpm, setWpm] = useState(0)
  const [acc, setAcc] = useState(100)
  const [lastHit, setLastHit] = useState(null)
  const [floaters, setFloaters] = useState([])
  const [pHitFx, setPHitFx] = useState(false)
  const [bHitFx, setBHitFx] = useState(false)
  const [pShieldFx, setPShieldFx] = useState(false)
  const [bShieldFx, setBShieldFx] = useState(false)
  const [bCharging, setBCharging] = useState(false)
  const [shakeFx, setShakeFx] = useState(false)
  const [flash, setFlash] = useState(null)
  const [result, setResult] = useState(null)

  const stats = useRef({
    keys: 0, correct: 0, errors: {}, chars: 0,
    start: Date.now(), dmg: 0, blocked: 0, streak: 0, maxStreak: 0, peakWpm: 0
  })
  const floaterId = useRef(0)
  const resultRef = useRef(null)
  resultRef.current = result
  const timeRef = useRef(99)

  const addFloater = useCallback((text, side, kind) => {
    const id = ++floaterId.current
    const x = side === 'left' ? 14 + Math.random() * 10 : 62 + Math.random() * 10
    setFloaters(fs => [...fs, { id, text, kind: kind || '', x, y: 170 + Math.random() * 30 }])
    setTimeout(() => setFloaters(fs => fs.filter(f => f.id !== id)), 950)
  }, [])

  const commit = useCallback((laneId, prog) => {
    lockedRef.current = laneId
    progressRef.current = prog
    setLocked(laneId)
    setProgress(prog)
  }, [])

  // ---- fire a completed lane ----
  const fireMove = useCallback((lane) => {
    const s = stats.current
    if (wsRef.current && wsRef.current.readyState === 1) {
      try {
        wsRef.current.send(JSON.stringify({ type: 'action', lane: lane.id, word: lane.word, arch: arch.id }))
      } catch (_) {}
    }
    if (lane.id === 'atk') {
      let dmg = Math.round(7 + lane.word.length * 1.3)
      let crit = Math.random() < 0.15
      if (arch.id === 'heavy' && lane.word.length >= 8) { dmg = Math.round(dmg * 1.6); crit = true }
      if (crit) dmg = Math.round(dmg * 1.5)
      if (odRef.current >= 100) {
        dmg += 30
        odRef.current = 0
        setOd(0)
        setFlash('volt')
        setTimeout(() => setFlash(null), 520)
        addFloater('OVERDRIVE RELEASE', 'right', 'crit')
      }
      s.dmg += dmg
      s.streak += 1
      s.maxStreak = Math.max(s.maxStreak, s.streak)
      setLastHit(dmg)
      setCombo(c => c + 1)
      setBHp(h => { const nh = Math.max(0, h - dmg); setTimeout(() => setBGhost(nh), 450); return nh })
      setBHitFx(true)
      setTimeout(() => setBHitFx(false), 200)
      addFloater('-' + dmg + (crit ? ' CRIT!' : ''), 'right', crit ? 'crit' : '')
      hitThud()
    } else if (lane.id === 'def') {
      shieldRef.current = Date.now() + 2500
      setPShieldFx(true)
      setTimeout(() => setPShieldFx(false), 700)
      s.streak += 1
      s.maxStreak = Math.max(s.maxStreak, s.streak)
      setCombo(c => c + 1)
      addFloater('SHIELD UP', 'left', 'heal')
      parryPing()
    } else {
      let gain = 22
      if (arch.id === 'netrunner' && /[^a-zA-Z]/.test(lane.word)) gain = Math.round(gain * 1.5) + 8
      odRef.current = Math.min(100, odRef.current + gain)
      setOd(odRef.current)
      s.streak += 1
      s.maxStreak = Math.max(s.maxStreak, s.streak)
      setCombo(c => c + 1)
      addFloater('+' + gain + ' OVERDRIVE', 'right', 'volt-hit')
      overdriveSfx()
    }
    setLanes(ls => refreshLane(ls, lane.id, arch.id))
  }, [arch, addFloater])
  fireRef.current = fireMove

  // ---- global keydown: smart auto-lock, zero-lag local state ----
  useEffect(() => {
    const onKey = (e) => {
      if (resultRef.current) return
      if (e.metaKey || e.ctrlKey || e.altKey) return
      if (e.key.length !== 1) return
      const k = e.key.toLowerCase()
      const s = stats.current
      s.keys += 1
      let laneId = lockedRef.current
      let prog = progressRef.current
      if (!laneId) {
        const lane = lanesRef.current.find(l => l.word[0].toLowerCase() === k)
        if (!lane) {
          s.errors[k] = (s.errors[k] || 0) + 1
          typeError()
          return
        }
        laneId = lane.id
        prog = 0
      }
      const lane = lanesRef.current.find(l => l.id === laneId)
      const expected = lane.word[prog]
      if (expected && expected.toLowerCase() === k) {
        prog += 1
        s.correct += 1
        s.chars += 1
        setErrorInfo({ lane: laneId, pos: -1 })
        keyClick()
        if (prog >= lane.word.length) {
          fireRef.current(lane)
          laneId = null
          prog = 0
        }
      } else {
        const ek = (expected || '?').toUpperCase()
        s.errors[ek] = (s.errors[ek] || 0) + 1
        typeError()
        setErrorInfo({ lane: laneId, pos: prog })
        setShakeLane(laneId)
        setTimeout(() => setShakeLane(null), 220)
        setTimeout(() => setErrorInfo(ei => ({ ...ei, pos: -1 })), 500)
      }
      commit(laneId, prog)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [commit])

  // ---- end-of-match ----
  const endMatch = useCallback((banner, outcome) => {
    if (resultRef.current) return
    setResult({ banner, outcome })
  }, [])

  useEffect(() => {
    if (result) return
    if (bHp <= 0) endMatch('K.O.', 'VICTORY')
    else if (pHp <= 0) endMatch('K.O.', 'DEFEAT')
  }, [bHp, pHp, result, endMatch])

  useEffect(() => {
    if (result || practice) return
    const t = setInterval(() => {
      timeRef.current -= 1
      setTimeLeft(timeRef.current)
      if (timeRef.current <= 0) {
        clearInterval(t)
        setPHp(ph => {
          setBHp(bh => {
            endMatch('TIME UP', ph > bh ? 'VICTORY' : ph < bh ? 'DEFEAT' : 'DRAW')
            return bh
          })
          return ph
        })
      }
    }, 1000)
    return () => clearInterval(t)
  }, [result, practice, endMatch])

  // ---- bot AI (demo mode stand-in) ----
  useEffect(() => {
    if (practice || !demoLive || result) return
    let alive = true, t1, t2
    const cycle = () => {
      if (!alive) return
      const wait = Math.max(1200, 3400 - handicap * 14) + Math.random() * 900
      t1 = setTimeout(() => {
        if (!alive) return
        setBCharging(true)
        t2 = setTimeout(() => {
          if (!alive) return
          setBCharging(false)
          const dmg = Math.round((6 + Math.random() * 8) * (handicap / 100)) + 2
          if (Date.now() < shieldRef.current) {
            stats.current.blocked += dmg
            setPShieldFx(true)
            setTimeout(() => setPShieldFx(false), 700)
            addFloater('PARRY // BLOCKED', 'left', 'heal')
            parryPing()
          } else {
            setPHp(h => { const nh = Math.max(0, h - dmg); setTimeout(() => setPGhost(nh), 450); return nh })
            setCombo(0)
            stats.current.streak = 0
            setPHitFx(true)
            setTimeout(() => setPHitFx(false), 200)
            setShakeFx(true)
            setTimeout(() => setShakeFx(false), 340)
            setFlash('red')
            setTimeout(() => setFlash(null), 420)
            addFloater('-' + dmg, 'left')
            hitThud()
          }
          cycle()
        }, 1300)
      }, wait)
    }
    cycle()
    return () => { alive = false; clearTimeout(t1); clearTimeout(t2) }
  }, [practice, demoLive, result, handicap, addFloater])

  // ---- live WPM / accuracy telemetry ----
  useEffect(() => {
    const t = setInterval(() => {
      const s = stats.current
      const mins = (Date.now() - s.start) / 60000
      const w = mins > 0 ? Math.round((s.chars / 5) / mins) : 0
      s.peakWpm = Math.max(s.peakWpm, w)
      setWpm(w)
      setAcc(s.keys ? Math.round((s.correct / s.keys) * 1000) / 10 : 100)
    }, 400)
    return () => clearInterval(t)
  }, [])

  // ---- WebSocket bridge (live mode): ws://127.0.0.1:8000/ws/{room_id} ----
  useEffect(() => {
    if (demoLive || !cfg.roomCode) return
    let ws = null
    try {
      const WS_BASE = (import.meta.env.VITE_WS_URL || 'ws://127.0.0.1:8000').replace(/\/$/, '')
      ws = new WebSocket(WS_BASE + '/ws/' + cfg.roomCode)
      wsRef.current = ws
      ws.onopen = () => {
        try { ws.send(JSON.stringify({ type: 'join', name: cfg.nickname, arch: arch.id })) } catch (_) {}
      }
      ws.onmessage = (ev) => {
        try {
          const m = JSON.parse(ev.data)
          if (m.type === 'state') {
            if (typeof m.bHp === 'number') setBHp(m.bHp)
            if (typeof m.pHp === 'number') setPHp(m.pHp)
            if (typeof m.od === 'number') { odRef.current = m.od; setOd(m.od) }
          }
        } catch (_) {}
      }
      ws.onclose = () => { wsRef.current = null }
      ws.onerror = () => {}
    } catch (_) {}
    return () => { if (ws) { try { ws.close() } catch (_) {} } }
  }, [demoLive, cfg.roomCode, cfg.nickname, arch.id])

  // ---- post-match stats ----
  const s = stats.current
  const mins = Math.max((Date.now() - s.start) / 60000, 1 / 60)
  const avgWpm = Math.round((s.chars / 5) / mins)
  const weakest = Object.entries(s.errors).sort((a, b) => b[1] - a[1]).slice(0, 3).map(([k]) => k)
  const youStats = {
    name: cfg.nickname, peak: s.peakWpm, avg: Math.max(avgWpm, wpm),
    acc: (s.keys ? (s.correct / s.keys) * 100 : 100).toFixed(1),
    dmg: s.dmg, blocked: s.blocked, streak: s.maxStreak, handicap
  }
  const foeStats = {
    name: foe.name, peak: Math.round(handicap * 1.15), avg: handicap,
    acc: (96 + Math.random() * 3).toFixed(1), dmg: Math.round(100 - pHp),
    blocked: 0, streak: Math.floor(3 + handicap / 10), handicap
  }
  const bOd = Math.min(99, Math.floor((99 - timeLeft) * 1.4))

  return (
    <div className={'arena' + (shakeFx ? ' shake' : '')}>
      <div className="arena-topline">
        <button className={'demo-pill' + (demoLive ? '' : ' off')} onClick={() => setDemoLive(!demoLive)}>
          BOT SIM // {demoLive ? 'ON' : 'OFF'}
        </button>
        <span>SYS.MODE // {cfg.mode.toUpperCase()}</span>
        <span>INPUT.BUFFER // READY</span>
        <span>ARCHETYPE // {arch.name}</span>
        <button className="exit-btn" onClick={onExit}>ABORT ▸ LOBBY</button>
      </div>

      <HUD
        pName={cfg.nickname} pArch={arch.name}
        pHp={pHp} pGhost={pGhost} pOd={od}
        bName={foe.name} bArch={foe.arch}
        bHp={bHp} bGhost={bGhost} bOd={bOd}
        timeLeft={practice ? '∞' : timeLeft} combo={combo}
      />

      <Stage
        pName={cfg.nickname} bName={foe.name}
        pHit={pHitFx} bHit={bHitFx} bCharging={bCharging}
        pShield={pShieldFx} bShield={bShieldFx}
        floaters={floaters}
      />

      <TypingDeck lanes={lanes} locked={locked} progress={progress} errorInfo={errorInfo} shakeLane={shakeLane} />

      <div className="telemetry">
        <div className="tele-item">
          <span className="tele-label">WPM</span>
          <span className="tele-val volt">{wpm}</span>
        </div>
        <div className="tele-item">
          <span className="tele-label">ACC</span>
          <span className="tele-val blue">{acc.toFixed(1)}%</span>
        </div>
        <div className="tele-item">
          <span className="tele-label">LAST HIT</span>
          <span className="tele-val red">{lastHit ? lastHit + ' DMG' : '—'}</span>
        </div>
        <div className="tele-item">
          <span className="tele-label">STREAK</span>
          <span className="tele-val">{s.maxStreak}<small> BEST</small></span>
        </div>
        <div className="tele-item">
          <span className="tele-label">SHIELD</span>
          <span className="tele-val blue">
            {Date.now() < shieldRef.current ? 'ACTIVE' : 'STANDBY'}
          </span>
        </div>
      </div>

      {flash && <div className={'arena-flash ' + flash} />}
      <div className="scanlines" />

      {result && (
        <PostMatch
          result={result.outcome === 'VICTORY' ? 'VICTORY' : result.outcome === 'DEFEAT' ? 'DEFEAT' : 'DRAW'}
          you={youStats} foe={foeStats} weakest={weakest}
          onRematch={onRematch} onLobby={onExit}
        />
      )}
    </div>
  )
}
