# Food Court — Manolo's Big Bite

Food Court is a four-level Pygame arcade game for Robot Programming. This branch
contains the ROS1 game, the ROS2 listener and the custom interfaces for the
source-built bridge. Team surnames: Méndez, Otero and Nedelcu.

## Requirements

- Ubuntu 20.04 with ROS Noetic, ROS2 Foxy, Catkin, colcon and a graphical display.
- Python 3 and Pygame 2.6.1 for the ROS1 game.
- Git and xterm. The launcher opens separate xterm windows for the profile and
  keyboard nodes.
- The Foxy rosbag2 tools and the packaged bridge for the standard topic.

```bash
sudo apt install git xterm python3-pip python3-colcon-common-extensions   ros-foxy-rosbag2 ros-foxy-ros1-bridge ros-foxy-rosidl-default-generators
python3 -m pip install --user pygame==2.6.1
```

If you are already in a root shell, omit `sudo` and install Pygame as the same
user that runs the game.

## Build and launch ROS1

Clone the `ROS` branch into a dedicated Catkin workspace. Use the actual GitHub
repository URL when prompted.

```bash
mkdir -p ~/foodcourt_ros1_ws/src
read -r -p 'GitHub repository URL: ' repository_url
git clone --branch ROS "$repository_url" ~/foodcourt_ros1_ws/src/foodcourt

source /opt/ros/noetic/setup.bash
cd ~/foodcourt_ros1_ws
catkin_make
source devel/setup.bash
roslaunch robot_info robot_info.launch
```

Type a full name, username and age in **Food Court - Player Profile**. When the
greeting appears, focus **Food Court - Keyboard Controls** and press Enter to
start. Use the arrow keys to move, Space to dash, P to pause, R to restart and Q
to finish the run. Keys pressed in the game window are ignored, so every command
travels through `/keyboard_control`. The launch terminal shows the raw result
and the percentage.
Press Ctrl+C in the launch terminal to stop the session.

For a manual run, source Noetic and `~/foodcourt_ros1_ws/devel/setup.bash` in
every terminal. Run `roscore`, then run each node in its own terminal:

```bash
rosrun game_pr result_game_node.py
rosrun game_pr game_node.py
rosrun game_pr info_user_node.py
rosrun game_pr control_node.py
```

### ROS interface overview

| Interface | Type | Flow |
| --- | --- | --- |
| `/user_information` | `game_msgs/GameUserMsg` | Profile node → game and result nodes. The extra also forwards it to ROS2. |
| `/keyboard_control` | `std_msgs/String` | Control node → game node and, via the bridge, ROS2 listener. |
| `/result_information` | `std_msgs/Int64` | Game node → result node. The value is peak weight in grams. |
| `/difficulty` | `robotinfo_msgs/SetGameDifficulty` | Game node serves requests on the welcome screen. |
| `/user_score` | `robotinfo_msgs/GetUserScore` | Result node requests the user's final campaign percentage. |

In a second Noetic terminal, use these commands while the game is on the
welcome screen:

```bash
source /opt/ros/noetic/setup.bash
source ~/foodcourt_ros1_ws/devel/setup.bash
rosservice call /difficulty "change_difficulty: 'easy'"
rosparam get /game_node/user_name
rosparam get /game_node/screen_param
rosparam set /game_node/change_player_color 1
```

Difficulty scales the base level timer: easy is 120%, medium is 100% and hard
is 80%. Requests during the game or on the final screen return `success: False`.
The private parameters report the full player name and `phase1`, `phase2` or
`phase3`. Color values 1, 2 and 3 select red, purple and blue. Campaign progress
is 0% at 70 kg, 100% at 200 kg, and rounded to the nearest integer in between.

## Build and run the ROS2 listener

Use a fresh terminal to build the ROS2 packages. The Catkin workspace excludes
the repository's `ros2` subtree from its ROS1 build.

```bash
source /opt/ros/foxy/setup.bash
repo="$HOME/foodcourt_ros1_ws/src/foodcourt"
mkdir -p ~/foodcourt_ros2_ws
cd ~/foodcourt_ros2_ws
colcon build --base-paths "$repo/ros2/robot_info2" "$repo/ros2/robot_info_msgs"
source install/setup.bash
ros2 run robot_info2 robot_info2_node
```

For the packaged bridge, open another terminal while the ROS1 game and ROS2
listener are up:

```bash
source /opt/ros/noetic/setup.bash
source /opt/ros/foxy/setup.bash
ros2 run ros1_bridge dynamic_bridge
```

Focus the keyboard window and send some arrow-key commands. The ROS2 listener
should log each command. To capture the required topic, open another terminal:

```bash
source /opt/ros/foxy/setup.bash
cd ~/foodcourt_ros2_ws
ros2 bag record -o robot_info2.bag /keyboard_control
```

Send several commands, stop the recorder with Ctrl+C and run
`ros2 bag info robot_info2.bag`. Check that the topic is `/keyboard_control`
with a positive message count. Include the whole `robot_info2.bag` directory in
the submission.

## Extra: bridge the custom message and services

Build the Foxy bridge from source after building both interface workspaces.
Use a fresh terminal and keep the bridge source outside the coursework repo.

```bash
mkdir -p ~/foodcourt_bridge_ws/src
cd ~/foodcourt_bridge_ws
git clone --depth 1 --branch release/foxy/ros1_bridge/0.9.7-1   https://github.com/ros2-gbp/ros1_bridge-release.git src/ros1_bridge

source /opt/ros/noetic/setup.bash
source ~/foodcourt_ros1_ws/devel/setup.bash
source /opt/ros/foxy/setup.bash
source ~/foodcourt_ros2_ws/install/local_setup.bash
CMAKE_BUILD_PARALLEL_LEVEL=2 colcon build --packages-select ros1_bridge
source install/local_setup.bash
ros2 run ros1_bridge dynamic_bridge --print-pairs
```

Look for `GameUserMsg`, `GetUserScore` and `SetGameDifficulty` in the printed
pairs. Stop the packaged bridge with Ctrl+C and run the source-built version
from the bridge terminal using `ros2 run ros1_bridge dynamic_bridge`. For the
extra, perform the remaining checks with this source-built bridge running.

In a Foxy terminal with `~/foodcourt_ros2_ws/install/setup.bash` sourced, start
the following listener before entering the profile in the game's profile
window:

```bash
ros2 topic echo /user_information robot_info_msgs/msg/GameUserMsg
```

Use a second Foxy terminal with the same workspace sourced to change difficulty
from the welcome screen. After starting and ending the run, query the result
using the username entered in the profile window (replace `tester` below).

```bash
ros2 service call /difficulty robot_info_msgs/srv/SetGameDifficulty "{change_difficulty: easy}"
ros2 service call /user_score robot_info_msgs/srv/GetUserScore "{username: tester}"
```

The difficulty call should report `success: true`; the score call should return
an integer percentage that matches the ROS1 result node.

## Standalone game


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

### Standalone controls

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

### Levels, scoring and lives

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

### Difficulty

| Level | Hitbox | Player speed | Food speed | Spawn interval | Vegetable chance |
|---|---|---:|---:|---:|---:|
| 1 | 42 × 42 px | 260 px/s | 165 px/s | 1.00 s | 52% |
| 2 | 63 × 63 px | 240 px/s | 195 px/s | 0.78 s | 62% |
| 3 | 91 × 91 px | 215 px/s | 230 px/s | 0.56 s | 69% |
| 4 | 126 × 126 px | 175 px/s | 270 px/s | 0.40 s | 75% |

Each level has its own player size and speed, regardless of weight fluctuations.
The final ten seconds add a pulsing red border, large countdown and a 25% shorter
normal spawn interval. Settings are defined in `LEVELS` in `game.py`.

### Arcade features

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

### Screens and animations

The welcome screen waits for a key. A 2.6-second food avalanche on a red/orange
background introduces each level and retry, displaying its goal, timer and lives.
After Level 4, Manolo inflates and bursts into cartoon particles for 2.8 seconds,
then graduates in Robotics with a gown, purple stole, cap and diploma. End screens
show results and restart/exit controls. Animations consume no gameplay time.

### Arena and optional artwork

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

### Code and verification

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
