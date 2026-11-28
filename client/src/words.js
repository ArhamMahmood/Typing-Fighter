// Word pools per combat lane + fighter archetype definitions.

const ATK = [
  'crimson', 'jacket', 'rocket', 'thunder', 'matrix', 'circuit', 'havoc', 'piston',
  'glacier', 'viper', 'turbine', 'socket', 'blizzard', 'falcon', 'dagger', 'hammer',
  'siege', 'cobalt', 'phantom', 'razor', 'bullet', 'tempest', 'anvil', 'vulture',
  'cyclone', 'furnace', 'goliath', 'hornet', 'ironclad', 'jackal'
]

const DEF = [
  'guard', 'parry', 'block', 'dash', 'clash', 'brace', 'swift', 'counter',
  'evade', 'aegis', 'barrier', 'guardian'
]

const ULT = [
  'overclock~7', 'synthesis#9', 'hyperdrive-x', 'quantum!flux', 'nebula-42',
  'zeroday!root', 'oblivion_9', 'megahertz#4', 'singularity-0', 'dragonfist-88',
  'terminal!run', 'voltstorm-13', 'nightmare-66'
]

const ULT_NET = [
  '0verride#x', '!nv4de-sys', 'r00tsh3ll-9', 'gl!tch-404', 'dec0y-77#', 'ph4nt0m!x'
]

export const ARCH_INFO = {
  striker:   { id: 'striker',   name: 'STRIKER',   label: 'BALANCED SPEED' },
  heavy:     { id: 'heavy',     name: 'HEAVY',     label: 'LONG-WORD DAMAGE' },
  netrunner: { id: 'netrunner', name: 'NETRUNNER', label: 'SYMBOL OVERDRIVE' }
}

export const BOT_ROSTER = [
  { name: 'V0ID-RUNNER', arch: 'NETRUNNER' },
  { name: 'KEYSLAYER',   arch: 'STRIKER' },
  { name: 'JINX-9',      arch: 'HEAVY' },
  { name: 'HEXMAULER',   arch: 'STRIKER' }
]

const pick = a => a[Math.floor(Math.random() * a.length)]

export function nextWord(lane, arch) {
  if (lane === 'atk') return pick(ATK)
  if (lane === 'def') return pick(DEF)
  return arch === 'netrunner' && Math.random() < 0.6 ? pick(ULT_NET) : pick(ULT)
}

// Build a full set of 3 lanes with unique first letters (auto-lock requires this).
export function newLanes(arch) {
  const lanes = []
  const used = new Set()
  for (const id of ['atk', 'def', 'ult']) {
    let w = nextWord(id, arch), g = 0
    while (used.has(w[0].toLowerCase()) && g++ < 60) w = nextWord(id, arch)
    used.add(w[0].toLowerCase())
    lanes.push({ id, word: w })
  }
  return lanes
}

// Swap in a fresh word for one lane, keeping first letters unique across lanes.
export function refreshLane(lanes, id, arch) {
  const others = lanes.filter(l => l.id !== id).map(l => l.word[0].toLowerCase())
  let w = nextWord(id, arch), g = 0
  while (others.includes(w[0].toLowerCase()) && g++ < 60) w = nextWord(id, arch)
  return lanes.map(l => (l.id === id ? { ...l, word: w } : l))
}
