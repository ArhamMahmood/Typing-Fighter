# TYPING FIGHTER — running it for real multiplayer

## 1. Start the backend

    cd server
    python3 -m venv .venv          # if you don't already have one
    source .venv/bin/activate      # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    uvicorn main:app --host 0.0.0.0 --port 8000

`--host 0.0.0.0` is important — it makes the server reachable from other
devices on your network, not just `localhost`.

## 2. Point the client at the backend

    cd client
    cp .env.example .env

Edit `.env` and set `VITE_WS_URL` (see comments in the file):
- Same machine only: `ws://127.0.0.1:8000`
- Friends on your Wi-Fi: `ws://<your-LAN-IP>:8000` (find your LAN IP with
  `ipconfig` on Windows or `ifconfig`/`ip a` on Mac/Linux)
- Public deployment: `wss://<your-deployed-backend-host>`

## 3. Start the client

    npm install
    npm run dev

Share `http://<your-LAN-IP>:5173` with friends on the same network (not
`localhost` — that only resolves on your own machine).

## Modes and what's actually live

- **Quick Match** — real matchmaking via the backend; pairs with another
  Quick Match player, or after 8s spawns an AI bot opponent, both via the
  real combat engine.
- **Custom Lobby** — real multiplayer over a 4-char room code, *unless*
  "BOT SIMULATION" is toggled ON in the staging room (that stays local/offline
  for solo testing).
- **Practice Dojo** — always local/offline (a passive dummy, no server
  involved), by design.

## Known limitations for this first pass

- The staging room's team slots are cosmetic placeholders — they don't yet
  show real-time join status from the server. For 2v2, extra players just
  join the same room code and the backend auto-balances teams; the lobby
  screen won't visually reflect who's actually connected yet.
- No reconnect handling — if a tab closes mid-match, that player's team
  forfeits immediately.
- Deploying the backend publicly (Render/Railway/Fly.io/etc.) and wiring a
  real domain + `wss://` is on you — this repo runs the server, it doesn't
  host it anywhere.
