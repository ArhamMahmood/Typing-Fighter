import React, { useState, useEffect } from 'react'
import TopBar from './components/TopBar.jsx'
import Lobby from './components/Lobby.jsx'
import Staging from './components/Staging.jsx'
import Arena from './components/Arena.jsx'
import { setMutedGlobal } from './audio.js'
import { BOT_ROSTER } from './words.js'

export default function App() {
  const [screen, setScreen] = useState('lobby') // lobby | staging | arena
  const [nickname, setNickname] = useState('PLAYER-01')
  const [archetype, setArchetype] = useState('striker')
  const [muted, setMuted] = useState(true)
  const [cfg, setCfg] = useState(null)
  const [matchId, setMatchId] = useState(0)

  useEffect(() => { setMutedGlobal(muted) }, [muted])

  const genCode = () => {
    const chars = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'
    return Array.from({ length: 4 }, () => chars[Math.floor(Math.random() * chars.length)]).join('')
  }

  return (
    <>
      <TopBar nickname={nickname} setNickname={setNickname} muted={muted} setMuted={setMuted} />

      {screen === 'lobby' && (
        <Lobby
          archetype={archetype}
          setArchetype={setArchetype}
          onQuick={() => {
            setCfg({
              mode: 'quick', roomCode: null, teamSize: 1, demo: false,
              handicap: 100, archetype, nickname, opponents: []
            })
            setScreen('arena')
          }}
          onCreate={size => {
            setCfg({ mode: 'custom', roomCode: genCode(), teamSize: size, demo: false, handicap: 100, archetype, nickname, opponents: [] })
            setScreen('staging')
          }}
          onJoin={code => {
            setCfg({ mode: 'custom', roomCode: code, teamSize: 1, demo: false, handicap: 100, archetype, nickname, opponents: [] })
            setScreen('staging')
          }}
          onPractice={() => {
            setCfg({ mode: 'practice', roomCode: null, teamSize: 1, demo: true, handicap: 60, archetype, nickname, opponents: [{ name: 'SPAR-DUMMY', arch: 'DOJO UNIT' }] })
            setScreen('arena')
          }}
        />
      )}

      {screen === 'staging' && cfg && (
        <Staging
          cfg={cfg}
          setCfg={setCfg}
          onStart={() => {
            if (cfg.demo && !cfg.opponents.length) {
              setCfg(c => ({ ...c, opponents: BOT_ROSTER.slice(0, c.teamSize || 1) }))
            }
            setScreen('arena')
          }}
          onBack={() => setScreen('lobby')}
        />
      )}

      {screen === 'arena' && cfg && (
        <Arena
          key={matchId}
          cfg={cfg}
          onExit={() => setScreen('lobby')}
          onRematch={() => setMatchId(i => i + 1)}
        />
      )}

    </>
  )
}
