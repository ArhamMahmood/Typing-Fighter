import React from 'react'

const TAGS = { atk: '[ATK] // STRIKE', def: '[DEF] // PARRY', ult: '[ULT] // OVERDRIVE' }
const DESCS = {
  atk: 'DIRECT HP DAMAGE',
  def: 'SHIELD 2.5S // BLOCKS NEXT HIT',
  ult: '+CHARGE // 100% RELEASES OVERDRIVE'
}

export default function TypingDeck({ lanes, locked, progress, errorInfo, shakeLane }) {
  return (
    <div className="deck">
      <div className="deck-head">
        <span>TACTICAL INPUT DECK</span>
        <span>INPUT.BUFFER // READY — TYPE ANY FIRST LETTER TO AUTO-LOCK A LANE</span>
      </div>
      <div className="lanes">
        {lanes.map(lane => {
          const isLocked = locked === lane.id
          const errHere = errorInfo.lane === lane.id && errorInfo.pos >= 0
          return (
            <div
              key={lane.id}
              className={
                'lane ' + lane.id + (isLocked ? ' locked' : '') + (shakeLane === lane.id ? ' shake-anim' : '')
              }
            >
              <span className="lane-tag">{TAGS[lane.id]}</span>
              {isLocked && <span className="lane-lock">LOCKED ▸</span>}
              <div className="lane-word">
                {lane.word.split('').map((c, i) => {
                  let cls = 'ch'
                  if (isLocked) {
                    if (i < progress) cls += ' matched'
                    else if (i === progress) cls += ' current'
                    if (errHere && i === errorInfo.pos) cls += ' error'
                  }
                  return (
                    <span key={i} className={cls}>
                      {c}
                    </span>
                  )
                })}
              </div>
              <div className="lane-desc">{DESCS[lane.id]}</div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
