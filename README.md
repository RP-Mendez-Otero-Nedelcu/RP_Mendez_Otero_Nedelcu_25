# Food Court — Manolo's Big Bite

A top-down retro arcade game built with Python and Pygame for Robot Programming.
Team surnames: **Méndez, Otero and Nedelcu**.

Complete four levels, from 70 kg to at least 200 kg, with three shared lives.
Collect burgers and pizza, avoid vegetables, and use timed power-ups. Manolo
becomes larger and slower as the level increases.

## Install and run

Requirements: **Python 3.10+**, **Pygame 2.6.1**, and a display that can show a
1280 × 720 window. No account, network connection or audio device is needed to play.

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements.txt
python game.py
```

Use `python3` instead of `python` where required. Python and Pygame must be installed;
this repository is source code rather than a standalone executable.

For an offline installation, download compatible wheels beforehand on a matching
operating system, Python version and architecture:

```sh
python -m pip download -r requirements.txt -d wheels
# On the offline computer:
python -m pip install --no-index --find-links wheels -r requirements.txt
```

## Controls

| Key | Action |
|---|---|
| Any key except Esc | Start from the welcome screen |
| Arrow keys | Continuous orthogonal movement |
| Space | Dash 120 px; four-second cooldown |
| P | Pause/resume gameplay or animations |
| R / Enter / Space | Restart the campaign from an end screen |
| Q | Exit from an end screen |
| Esc / close window | Exit |

The most recently pressed arrow wins; diagonals are disabled. Losing window focus
pauses the game and clears held keys. Press P to resume.

## Levels, scoring and lives

| Level | Starting weight | Goal | Minimum weight | Base time | Burger/pizza | Vegetable | Golden burger |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 70 kg | 95 kg | 50 kg | 55 s | +1,200 g | -2,000 g | +4,800 g |
| 2 | 95 kg | 125 kg | 75 kg | 58 s | +1,600 g | -2,600 g | +6,400 g |
| 3 | 125 kg | 160 kg | 105 kg | 60 s | +2,000 g | -3,200 g | +8,000 g |
| 4 | 160 kg | 200 kg | 140 kg | 64 s | +2,400 g | -3,800 g | +9,600 g |

- Running out of time or reaching/below the minimum weight costs one life.
- With lives remaining, retry the current level from its starting weight and base
  timer, at the centre, with food, combos and abilities reset. Levels never demote.
- Reaching/exceeding a goal unlocks the next level without restoring lives. Excess
  weight is not carried across checkpoints; peak campaign weight is preserved.
- The first entry to Level 2 adds eight seconds: 66 s on the first attempt and
  58 s on retries. This bonus cannot be repeated within the same campaign.
- Every third consecutive junk food doubles its normal reward and resets the
  combo. Vegetables break the combo. Golden burgers count toward the combo but
  always award their own fixed reward.
- Weight is stored in integer grams. The HUD displays kilograms to one decimal
  place; collision pop-ups show grams. Final score is peak campaign weight;
  the session record remains in memory until the application closes.
- Timeout is checked before that frame's collisions. A life loss or level change
  immediately stops the remaining collisions.

## Difficulty

| Level | Hitbox | Player speed | Food speed | Spawn interval | Vegetable chance |
|---|---|---:|---:|---:|---:|
| 1 | 42 × 42 px | 260 px/s | 165 px/s | 1.00 s | 52% |
| 2 | 63 × 63 px | 240 px/s | 195 px/s | 0.78 s | 62% |
| 3 | 91 × 91 px | 215 px/s | 230 px/s | 0.56 s | 69% |
| 4 | 126 × 126 px | 175 px/s | 270 px/s | 0.40 s | 75% |

Each level has its own player size and speed, regardless of weight fluctuations.
The final ten seconds add a pulsing red border, large countdown and a 25% shorter
normal spawn interval. Settings are defined in `LEVELS` in `game.py`.

## Arcade features

- **Golden burger:** appears every 10–15 seconds, travels at 1.5× normal speed and
  has a flashing halo.
- **Dash:** moves 120 px over 0.16 s, in the held/last facing direction (initially
  down). It respects arena boundaries and provides no invulnerability. Collisions
  are checked throughout the dash; direction is fixed until it finishes.
- **Shield:** initially scheduled at 14–20 s, then every 20–28 s. One pickup blocks
  one vegetable without losing weight or combo, or expires after 12 s. It cannot
  stack or refresh an active shield, and does not prevent timeout.
- **Vegetable waves:** approximately every 12–18 s, two to five lanes are marked
  for one second before vegetables enter from outside the screen. Occupied entry
  points can skip individual objects to avoid overlapping spawns.
- **Magnet burger, Levels 3–4:** first scheduled at 4–6 s, then attempted every
  14–18 s without duplicate/active pickups. Grants a normal burger reward and
  eight seconds of attraction for burgers, pizza and golden burgers within
  300 px. Food must still collide with Manolo. Vegetables, shields and the magnet
  pickup keep their usual routes. Blocked entry points trigger another attempt.
- **Party pizza, Levels 3–4:** first scheduled at 12–15 s, then attempted every
  18–22 s. Grants a normal reward and converts existing vegetables into burgers
  or pizza in place. For eight seconds, newly spawned vegetables, including waves,
  also become junk food. Already converted food remains after expiration. The
  effect combines with the magnet and does not replace other power-ups.
- Abilities, timers and spawn schedules pause with P and reset on checkpoints,
  life loss or campaign restart.

## Screens and animations

The welcome screen waits for a key. A 2.6-second food avalanche on a red/orange
background introduces each level and retry, displaying its goal, timer and lives.
After Level 4, Manolo inflates and bursts into cartoon particles for 2.8 seconds,
then graduates in Robotics with a gown, purple stole, cap and diploma. End screens
show results and restart/exit controls. Animations consume no gameplay time.

## Arena and optional artwork

Fixed window: **1280 × 720**, capped at **60 FPS** using `pygame.time.Clock()`.
The logical 6 × 6 arena occupies **x=430..850, y=150..570**, with 70 px lanes.
Movement is continuous, not tile-based. Manolo's entire hitbox stays inside it.

| Entry | Lanes, numbered from 1 | Centres | Direction |
|---|---|---|---|
| North | Columns 1, 3, 5 | x=465, 605, 745 | Down |
| South | Columns 2, 4, 6 | x=535, 675, 815 | Up |
| West | Rows 1, 3, 5 | y=185, 325, 465 | Right |
| East | Rows 2, 4, 6 | y=255, 395, 535 | Left |

Objects enter fully outside the screen at x=-40/1320 or y=-40/760. Food does not
collide with other food. The HUD occupies the top 86 px.

Artwork is loaded relative to `game.py`, not the current working directory.
Missing or unreadable files use built-in pixel-art graphics. The supplied version
uses those graphics and does not require external images or fonts.

```text
assets/
  background.png       # 1280 × 720, aligned with the arena
  manolo_level1.png    # transparent PNG, visibly purple clothing
  manolo_level2.png
  manolo_level3.png
  manolo_level4.png
  manolo_graduate.png  # optional graduation sprite
  burger.png
  pizza.png
  golden_burger.png
  magnet_burger.png
  party_pizza.png
  tomato.png
  lettuce.png
  shield.png
  font.ttf             # optional; Pygame's bundled font is the fallback
```

Legacy `manolo_phase1.png` through `manolo_phase4.png` names are also supported.
Food sprites are scaled to 34 × 34 px; player sprites match the current hitbox.
Use square images with minimal transparent padding so artwork matches collisions.
Credit and license any replacement artwork appropriately.

## Code and verification

- `Jugador`: movement, size, weight and abilities.
- `Comida`: automatic lane travel and optional attraction.
- `Obstaculo(Comida)`: vegetable hazards.
- `Juego`: screens, levels, collisions, scoring, schedules and HUD.

The code uses floating-point positions and collision steps of at most 1/120 s.
After a long system stall, motion recovery is capped at 0.25 s to avoid large
bursts; the countdown still accounts for elapsed time. Real FPS depends on hardware.

```sh
python -m unittest -v test_game.py
python game.py --smoke-test --seed 7 --screenshot preview.png
python game.py --seed 7
```

The supplied **46 tests** cover the campaign, checkpoints, lives, rewards, combos,
collisions, movement, screens, dash, shield, waves, magnet, party pizza and combined
power-ups. Screenshot examples include `preview.png`, `preview_magnet.png`,
`preview_party.png` and `preview_graduation.png`.

## Robot Programming submission

Repository: `RP_Mendez_Otero_Nedelcu_25`. Required branches: **Game** and **ROS**.
`game.py` and the playable project are available in **Game**. The assignment asks
for a ROS branch; this submission does not implement a ROS application.

The game implements the assignment's welcome screen, keyboard controls, moving
obstacles, collision consequences, scoring/HUD, end screens, increasing difficulty,
purple player and fixed screen size. This README documents installation and play.

The group must also:

1. Register all three members in Aula Global.
2. Give teammates and the professor (`sdie@ing.uc3m.es`) repository access.
3. Upload the gameplay recording to Aula Global in MP4 or a similar format.

The recording is supplied separately as **demo.mov**, approximately 2 minutes and
31 seconds, showing gameplay and victory. Videos are excluded from this code
repository. `animations.mp4`, if used separately, is a preview of test scenes.
The assignment states that the game must work before class on **16 October**;
its required repository suffix `_25` is retained as written in the assignment.
