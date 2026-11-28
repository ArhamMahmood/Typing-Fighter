import React from 'react'

const ARCH = [
  { id: 'striker',   name: 'STRIKER',   desc: 'BALANCED SPEED // BASE KIT' },
  { id: 'heavy',     name: 'HEAVY',     desc: '+60% DMG ON LONG WORDS' },
  { id: 'netrunner', name: 'NETRUNNER', desc: 'BONUS OVERDRIVE ON SYMBOLS / NUMBERS' }
]

export default function Lobby({ archetype, setArchetype, onQuick, onCreate, onJoin, onPractice }) {
  const [joinCode, setJoinCode] = React.useState('')
  const [size, setSize] = React.useState(1)
  return (
    <main className="lobby">
      <div className="lobby-head">
        <div className="mono-label">COMMAND DECK // SELECT OPERATION</div>
        <h1 className="lobby-title">TYPE. STRIKE. <em>WIN.</em></h1>
      </div>

      <div className="mode-grid">
        <div className="mode-card primary clip">
          <span className="mode-tag">RANKED</span>
          <div>
            <div className="mode-title">QUICK<br />MATCH</div>
            <div className="mode-meta">1V1 // INSTANT QUEUE // RANKED DUEL</div>
          </div>
          <div>
            <p className="mode-desc">
              Drop straight into a ranked duel. No staging rooms, no waiting — the queue
              finds your opponent while your fingers are still warming up.
            </p>
            <button className="btn btn-volt" style={{ marginTop: 14 }} onClick={onQuick}>
              ENTER QUEUE ▸
            </button>
          </div>
        </div>

        <div className="mode-card clip">
          <span className="mode-tag">PRIVATE</span>
          <div>
            <div className="mode-title" style={{ fontSize: 30 }}>CUSTOM LOBBY</div>
            <div className="mode-meta" style={{ marginBottom: 10 }}>1V1 / 2V2 // INVITE ONLY</div>
            <div className="size-row">
              <button className={'btn' + (size === 1 ? ' btn-volt' : '')} onClick={() => setSize(1)}>1V1</button>
              <button className={'btn' + (size === 2 ? ' btn-volt' : '')} onClick={() => setSize(2)}>2V2</button>
            </div>
            <button className="btn" style={{ marginTop: 8, width: '100%' }} onClick={() => onCreate(size)}>
              CREATE ROOM ▸
            </button>
            <div className="join-row">
              <input
                className="join-input"
                placeholder="CODE"
                maxLength={4}
                value={joinCode}
                spellCheck="false"
                onChange={e => setJoinCode(e.target.value.toUpperCase().replace(/[^A-Z0-9]/g, ''))}
              />
              <button className="btn" disabled={joinCode.length !== 4} onClick={() => onJoin(joinCode)}>
                JOIN
              </button>
            </div>
          </div>
        </div>

        <div className="mode-card clip">
          <span className="mode-tag">SOLO</span>
          <div>
            <div className="mode-title" style={{ fontSize: 30 }}>PRACTICE DOJO</div>
            <div className="mode-meta">VS SPAR-DUMMY // NOTHING ON THE LINE</div>
          </div>
          <div>
            <p className="mode-desc">
              Warm up against a passive dummy. Build WPM, test archetypes,
              zero incoming damage.
            </p>
            <button className="btn" style={{ marginTop: 10 }} onClick={onPractice}>
              ENTER DOJO ▸
            </button>
          </div>
        </div>
      </div>

      <div className="arc-strip">
        {ARCH.map(a => (
          <button
            key={a.id}
            className={'arc-card clip' + (archetype === a.id ? ' active' : '')}
            onClick={() => setArchetype(a.id)}
          >
            <div className="arc-name">{a.name}</div>
            <div className="arc-desc">{a.desc}</div>
          </button>
        ))}
      </div>
    </main>
  )
}
