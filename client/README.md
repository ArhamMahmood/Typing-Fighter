# TYPING FIGHTER // VER 0.9

Real-time multiplayer typing combat — React frontend. "Tactile Brutalist Arcade" aesthetic:
carbon/gunmetal panels, 1px structural borders, sharp clip-path geometry, Bebas Neue display +
JetBrains Mono telemetry. No gradients, no glassmorphism, no rounded bubbly cards.

## Run

    npm install
    npm run dev        # http://localhost:5173

Requires Node 18+. Built with Vite + React 18. All styles ship in src/styles.css — no Tailwind needed.

## Controls

Just type. The first letter you press auto-locks the matching lane — no clicking, no Enter:

    [ATK] red  lane  — medium word, direct HP damage (15% crit chance)
    [DEF] blue lane  — short word, 2.5s shield that parries the next incoming hit
    [ULT] volt lane  — long/complex word, charges Overdrive; at 100% your next strike
                       releases +30 bonus damage

Matched chars highlight white, current char is underlined, typos flash red and shake the lane.
The move fires the instant the final character is typed.

## Archetypes

    STRIKER   balanced kit
    HEAVY     +60% damage on words of 8+ chars (always crits)
    NETRUNNER leetspeak/symbol ULT words grant ~65% extra Overdrive

## Modes

  * QUICK MATCH 1V1 — instant queue, animated search timer, drops into a bot duel.
  * CUSTOM LOBBY 1V1/2V2 — 4-char invite code with copy button, join-by-code, staging room
    with Team Alpha vs Team Bravo slots, ready toggle, WPM equalizer (bot level 40–160%).
  * PRACTICE DOJO — passive dummy, no incoming damage, endless session.

## Bot simulation / offline testing

BOT SIM is ON by default everywhere. In the arena top bar you can flip BOT SIM OFF;
when a room code exists the client then attempts a live socket connection
(ws://127.0.0.1:8000/ws/{room_id}) — the local bot remains as fallback if nothing answers.

Minimal protocol (client → server):

    { "type": "join",   "name": "PLAYER-01", "arch": "striker" }
    { "type": "action", "lane": "atk", "word": "crimson", "arch": "striker" }

Server → client:

    { "type": "state", "pHp": 82, "bHp": 64, "od": 45 }

## Audio

Web Audio API synthesis only — mechanical key clicks, error buzzes, impact thuds, parry pings,
overdrive sweeps. Muted by default; toggle SOUND in the top bar.

## Structure

    src/App.jsx                  screen state machine (lobby → staging → arena → post-match)
    src/words.js                 lane word pools, archetypes, bot roster, unique-first-letter logic
    src/audio.js                 zero-asset Web Audio synth
    src/components/TopBar.jsx    wordmark, callsign input, ping, sound toggle
    src/components/Lobby.jsx     mode cards (asymmetric grid) + archetype strip
    src/components/Staging.jsx   teams, invite code, ready, equalizer, bot-sim switch
    src/components/Arena.jsx     game engine: auto-lock typing, bot AI, combat state
    src/components/HUD.jsx       mirrored segmented HP + chip-damage ghost bars, timer, combo, OD
    src/components/Stage.jsx     CSS fighter silhouettes, hit flash, barrier, floaters
    src/components/TypingDeck.jsx 3 color-coded lanes with live char highlighting
    src/components/PostMatch.jsx  K.O./VICTORY/DEFEAT banner, stat table, weakest keys
