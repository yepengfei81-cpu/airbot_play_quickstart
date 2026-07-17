# AirBot Play Quickstart Guide

[中文](README.md) | **English**

Minimal onboarding repo for the lab's AirBot Play robot arms: starting from a fresh Ubuntu machine, set up the environment, launch the arms, and get keyboard control and leader-follower teleoperation running.

```
airbot_play_quickstart/
├── README.md                    # Chinese version
├── README_EN.md                 # This document
├── requirements.txt             # pip dependencies (incl. local SDK wheel)
├── play_sdk.py                  # High-level wrapper: single/dual arm + RealSense cameras (optional)
├── installers/
│   ├── airbot-configure_5.1.6-1_all.deb   # CAN setup + airbot_fsm launch script
│   └── airbot_py-5.1.6-py3-none-any.whl   # Python SDK (self-contained, incl. gRPC code)
└── examples/
    ├── 01_read_state.py         # Read state (read-only, for verifying the setup)
    ├── 02_basic_moves.py        # Home / joint motion / Cartesian motion / gripper
    ├── 03_keyboard_control.py   # Keyboard end-effector control + one-key homing
    ├── 04_teleop.py             # Leader-follower teleop: one side or both arms (--side both)
    ├── 05_dual_arm.py           # Simultaneous dual-arm control (play_sdk dual-arm mode)
    └── 06_cameras.py            # Camera test: enumerate/snapshot/preview (no arm control)
```

---

## 1. Hardware and Port Conventions

Each arm connects to the PC through one USB2CAN adapter, and each arm gets one CAN interface and one gRPC port. **The lab-wide convention is as follows — please do not change it:**

| Arm | CAN | gRPC port | Launch command |
|---|---|---|---|
| Right powered arm (with motors) | can0 | 50050 | `airbot_fsm -i can0 -p 50050` |
| Right leader arm (passive, for teleop) | can1 | 50051 | `airbot_fsm -i can1 -p 50051` |
| Left powered arm (with motors) | can2 | 50052 | `airbot_fsm -i can2 -p 50052` |
| Left leader arm (passive, for teleop) | can3 | 50053 | `airbot_fsm -i can3 -p 50053` |

Mnemonic: **CAN number = last digit of the port**; powered arms are even (0/2), leader arms are odd (1/3); right side first (0/1), left side second (2/3).

> **CAN interfaces are named in USB plug-in order: the first adapter plugged in becomes can0, the second can1, and so on.** So strictly plug in the USB cables one by one in the order right-powered → right-leader → left-powered → left-leader, and confirm each with `ip -br link | grep can` before plugging the next.

### Camera Serial Numbers

The lab's three RealSense cameras have fixed serial numbers (use them directly in code):

| Camera | Serial number (SN) |
|---|---|
| Head (environment) camera | `230422271972` |
| Right wrist camera | `230422271433` |
| Left wrist camera | `218622271178` |

Cameras are not needed for pure arm control; to use them, first run `pip install numpy pyrealsense2`, see section 5.2.

---

## 2. Environment Setup (fresh machine, from zero)

Requirements: Ubuntu 20.04 / 22.04, sudo access, internet connection.

> The two vendor-private installers (the deb and the SDK wheel) are **already bundled in this repo's `installers/`** — no need to hunt for them. Everything else (Docker, Python, pip packages, the robot's Docker image) is fetched automatically from the public internet. In other words: **this repo + an internet connection is all you need to set up the full environment.** For offline machines, see the last FAQ entry.

### 2.1 Install Docker

The low-level driver behind `airbot_fsm` runs in a Docker container (the image is hosted on Aliyun Shanghai, fast to pull within China):

```bash
sudo apt update
sudo apt install -y docker.io
sudo systemctl enable --now docker

# Let the current user run docker without sudo (takes effect after re-login or newgrp)
sudo usermod -aG docker $USER
newgrp docker
```

### 2.2 Install airbot-configure (CAN setup + launch script)

```bash
cd airbot_play_quickstart
sudo apt install -y ./installers/airbot-configure_5.1.6-1_all.deb
```

After installation the system has:
- udev rules: USB2CAN adapters are brought up automatically at 1 Mbps as canX interfaces
- `/usr/local/bin/airbot_fsm`: the arm driver launch script
- `can-utils` (candump and other debugging tools)

### 2.3 Python Environment + SDK

conda recommended (venv also works), Python 3.10+:

```bash
conda create -n airbot python=3.10 -y
conda activate airbot

cd airbot_play_quickstart
pip install -r requirements.txt        # installs the local SDK wheel from installers/
```

Verify the installation:

```bash
python -c "from airbot_py.arm import AIRBOTArm; print('SDK OK')"
```

> To use the RealSense camera features of `play_sdk.py`, additionally run: `pip install numpy pyrealsense2 opencv-python`. Not needed for pure arm control.

---

## 3. Launching the Arms

### What is airbot_fsm (architecture in one diagram)

`airbot_fsm` is a few-line shell script that starts a Docker container **on your PC**, which runs the arm's complete driver stack (ROS2 + state machine + motion planning + gRPC server). The arm itself has no computer and runs no Docker — it only has motor drivers that speak CAN:

```
Your Python code (airbot_py SDK / play_sdk)
        │  gRPC (localhost:5005x)
        ▼
airbot_fsm = a Docker container on your PC (the arm's "brain")
        │  USB2CAN adapter (canX)
        ▼
The arm itself (motor drivers, the arm's "body")
```

One container per arm: running 4 arms = 4 containers on your PC, each listening on its own port and bound to its own CAN interface. Containers are removed automatically on `Ctrl+C`. **The first run pulls the image automatically from Aliyun (~685 MB)**; afterwards the local cache is used and startup is instant.

### Launch steps

1. Power on the arms and plug in the USB2CAN adapters in the agreed order;
2. Confirm all CAN interfaces are present:

   ```bash
   ip -br link | grep can
   # you should see can0 ~ can3 in state UP/UNKNOWN
   ```

3. **One terminal per arm**, launch per the convention (the first run pulls the Docker image automatically — be patient):

   ```bash
   airbot_fsm -i can0 -p 50050    # right powered arm
   airbot_fsm -i can1 -p 50051    # right leader arm
   airbot_fsm -i can2 -p 50052    # left powered arm
   airbot_fsm -i can3 -p 50053    # left leader arm
   ```

   If you only use one arm, only launch that one. Wait until the log shows the state `IDLE` before connecting with the SDK.

   > `airbot_fsm` creates an `airbot_logs/` folder in the **current directory** — it's best to always run it from a fixed directory (e.g. `~/airbot_logs_home`).

4. When done, `Ctrl+C` in the corresponding terminal.

---

## 4. Quickstart (examples)

Both single-arm and dual-arm are supported — pick what you need:

| What you want | Which script |
|---|---|
| Control right / left arm individually | `01`–`03` with `-p 50050` / `-p 50052` |
| Teleoperate right / left side individually | `04`, right by default / `--side left` |
| Teleoperate both arms simultaneously | `04 --side both` |
| Program both arms simultaneously | `05` (or use `play_sdk` dual-arm mode directly) |
| Test the cameras | `06` (works with arms powered off) |

```bash
conda activate airbot
cd airbot_play_quickstart/examples
```

### 4.0 Recommended test sequence for newcomers (lowest risk first; pass each step before the next)

**Before running any script that moves the arm, make sure the workspace is clear of people and obstacles, and keep a hand on the e-stop!**

| Stage | What | Command | Risk |
|---|---|---|---|
| 1 | Leader arm read-only: verifies the whole chain (deb/Docker/gRPC/SDK) | `01_read_state.py -p 50051`, then add `-w` and move the arm by hand to watch values change | Zero (leader arm has no motors) |
| 2 | Powered arm read-only | `01_read_state.py` | Zero (read-only) |
| 3 | First motion: homing → full basic-motion demo | `02_basic_moves.py --zero-only`, then the full version | Low (slow speed + per-step confirmation) |
| 4 | Keyboard control: short taps to test directions → `h` to home → `x` to quit | `03_keyboard_control.py` | Medium (moves while held, stops on release) |
| 5 | Right-side teleop: deliberately start with a large leader/follower pose gap to verify the alignment safeguard | `04_teleop.py` | Medium |
| 6 | Repeat stages 2–5 for the left arm | add `-p 50052` / `--side left` | Medium |
| 7 | Dual-arm: simultaneous control → simultaneous teleop | `05_dual_arm.py`, `04_teleop.py --side both` | Medium |
| 8 | Cameras: enumerate → snapshot and inspect the images | `06_cameras.py --list`, then `06_cameras.py` | Zero (no arm control) |

> Stage 4's keyboard control must run in a real terminal (it uses a curses UI) — do not run it inside an IDE debug panel.

### 4.1 Read state (no motion, verifies communication)

```bash
python 01_read_state.py              # right powered arm 50050
python 01_read_state.py -p 50051     # right leader arm
python 01_read_state.py -w           # print joint angles continuously; move the leader arm by hand
```

### 4.2 Basic motion: homing / joint / Cartesian / gripper

```bash
python 02_basic_moves.py             # every step requires pressing Enter, slow speed throughout
python 02_basic_moves.py --zero-only # homing only
```

### 4.3 Keyboard control

```bash
python 03_keyboard_control.py        # controls the right powered arm (50050) by default
```

| Key | Function |
|---|---|
| `w` / `s` | end-effector forward / backward along x |
| `a` / `d` | left / right along y |
| `q` / `e` | up / down along z |
| `u` `o` / `i` `k` / `j` `l` | roll / pitch / yaw |
| `[` / `]` | gripper close / open |
| `h` | **one-key homing** |
| `Enter` | toggle slow / default speed |
| `x` or `ESC` | quit |

Hold a key to move, release to stop (servo mode stops without fresh commands — inherently safe).

### 4.4 Leader-follower teleoperation (one side / both arms)

Drag the passive leader arm; the powered arm follows in real time at 100 Hz (gripper included):

```bash
python 04_teleop.py                # right side: leader 50051 -> follower 50050
python 04_teleop.py --side left    # left side: leader 50053 -> follower 50052
python 04_teleop.py --side both    # both arms simultaneously (all 4 airbot_fsm must be running)
```

If the leader/follower poses differ too much at startup, the script asks for confirmation and aligns the follower slowly first, avoiding a sudden jump.

### 4.5 Simultaneous dual-arm control

One `play_sdk.PlayRealRobot` object manages both powered arms; the demo homes, moves, and opens/closes both grippers simultaneously:

```bash
python 05_dual_arm.py              # right 50050 + left 50052, per-step confirmation
```

### 4.6 Camera test

No arm control — works with the arms powered off. First run `pip install numpy pyrealsense2 opencv-python`:

```bash
python 06_cameras.py --list    # enumerate connected cameras, labeled with convention names (head/right_wrist/left_wrist)
python 06_cameras.py           # snapshot one frame per camera to jpg (color + depth visualization)
python 06_cameras.py --show    # live preview (needs a GUI, press q to quit)
```

Snapshot mode opens cameras one at a time to avoid saturating USB bandwidth; missing cameras are skipped with a notice.

---

## 5. SDK Cheat Sheet

### 5.1 Low-level SDK: `airbot_py.arm.AIRBOTArm`

```python
from airbot_py.arm import AIRBOTArm, RobotMode, SpeedProfile

arm = AIRBOTArm(url="localhost", port=50050)
arm.connect()

# --- Planning mode: send one target, path is planned and executed (most common, safest) ---
arm.switch_mode(RobotMode.PLANNING_POS)
arm.set_speed_profile(SpeedProfile.SLOW)          # SLOW / DEFAULT / FAST
arm.move_to_joint_pos([0, 0, 0, 0, 0, 0])         # joint angles (rad), i.e. homing
arm.move_to_cart_pose([[0.3, 0, 0.25], [0, 0, 0, 1]])  # [[x,y,z],[qx,qy,qz,qw]]
arm.move_eef_pos(0.07)                            # gripper width (m), 0=closed 0.07=fully open

# --- Servo mode: continuous high-frequency commands, for teleop / real-time control ---
arm.switch_mode(RobotMode.SERVO_JOINT_POS)
arm.servo_joint_pos([...])                        # call continuously at ~100 Hz

# --- Read state (works in any mode) ---
q    = arm.get_joint_pos()     # 6 joint angles (rad)
pose = arm.get_end_pose()      # [[x,y,z], [qx,qy,qz,qw]]
eef  = arm.get_eef_pos()       # gripper position

# --- Gravity compensation: control released, the arm can be dragged by hand ---
arm.switch_mode(RobotMode.GRAVITY_COMP)

arm.disconnect()
```

Common control modes (`RobotMode`):

| Mode | Description |
|---|---|
| `PLANNING_POS` | Planning mode: send a single target (joint angles or Cartesian pose), planned and executed automatically. **Use this by default** |
| `PLANNING_WAYPOINTS` / `PLANNING_WAYPOINTS_PATH` | Planning mode: execute multiple waypoints continuously |
| `SERVO_JOINT_POS` / `SERVO_CART_POSE` | Servo mode: high-frequency tracking of joint angles / Cartesian pose, needs continuous commands |
| `SERVO_JOINT_VEL` / `SERVO_CART_TWIST` | Servo mode: joint / Cartesian velocity, stops when commands stop |
| `GRAVITY_COMP` | Gravity compensation: the arm can be dragged by hand, ignores motion commands |

> The SDK also ships official examples as ready-to-run commands after installing the wheel: `arm_kbd_ctrl`, `arm_follow`, `arm_joint_state`, etc. (source in `airbot_examples/` inside site-packages).

### 5.2 High-level wrapper: `play_sdk.PlayRealRobot`

Use it from the repo root (or copy `play_sdk.py` into your project); suited for full dual-arm + camera setups:

```python
from play_sdk import PlayRealRobot

# Single arm
with PlayRealRobot(port=50050, enable_cameras=False) as robot:
    robot.reset_to_zero()                     # homing
    robot.set_end_pose([0.3, 0, 0.25], [0, 0, 0, 1])
    robot.open_gripper()

# Dual arm + cameras (cameras need pip install numpy pyrealsense2; SNs are the lab convention)
with PlayRealRobot(left_port=50052, right_port=50050,
                   head_camera_serial="230422271972",
                   right_wrist_camera_serial="230422271433",
                   left_wrist_camera_serial="218622271178") as robot:
    robot.left.set_joint_positions([0]*6)     # home the left arm
    robot.right.close_gripper()               # close the right gripper
    color, depth = next(robot.head_camera)    # grab one frame from the head camera
    color, depth = next(robot.right_wrist_camera)
```

---

## 6. Safety Notes

1. **E-stop first**: whenever the arms are powered, keep the e-stop button within reach;
2. **Always start slow**: run any new code with `SpeedProfile.SLOW` first; only speed up after confirming the trajectory;
3. **Keep the workspace clear**: no people, monitors, or cups inside the arm's motion range;
4. The `FAST` profile is officially marked experimental and can overspeed and cause damage — don't use it outside teleoperation;
5. Servo-mode (SERVO_*) targets are not globally planned — a large target jump makes the arm lurch violently. Always align poses before teleoperation (see `04_teleop.py`);
6. Switch the arm back to `PLANNING_POS` + `DEFAULT` speed before your program exits (all examples in this repo already do this).

---

## 7. FAQ

**Q: No CAN interfaces in `ip -br link`?**
Re-plug the USB2CAN adapter and check `dmesg | tail`. Make sure the airbot-configure deb is installed (udev rule at `/etc/udev/rules.d/90-usb-can.rules`). If still missing, bring it up manually: `sudo /usr/local/bin/can_add.sh can0`.

**Q: CAN interfaces don't match the physical arms?**
canX is assigned in USB plug-in order. Plug one by one in the agreed order (right-powered → right-leader → left-powered → left-leader); or launch one arm at a time and use `01_read_state.py -w` while moving the arm by hand to identify it. For a permanent binding use `sudo airbot_bind_device`.

**Q: `airbot_fsm` reports a docker permission error?**
`sudo usermod -aG docker $USER`, then log out and back in (or `newgrp docker`).

**Q: SDK `connect()` returns False?**
Check in order: ① is the corresponding `airbot_fsm` terminal running and in state `IDLE`; ② does the port number match the `-p` used at launch; ③ is another program occupying this arm.

**Q: Commands sent but the arm doesn't move, and no error?**
Almost always a mode mismatch: planning commands (`move_to_*`) only work in `PLANNING_*` modes, servo commands (`servo_*`) only in the matching `SERVO_*` mode. Check with `arm.get_control_mode()`, then `switch_mode`.

**Q: Can the passive leader arm be "controlled"?**
No — it has no motors and can only be read (joint angles, gripper trigger). Its purpose is to serve as teleop input for the powered arm, see `04_teleop.py`.

**Q: How to upgrade/reinstall the SDK?**
`pip install --force-reinstall installers/airbot_py-5.1.6-py3-none-any.whl`. Ask the vendor (Discover Robotics) for newer wheels; the deb and wheel versions must match (currently both 5.1.6).

**Q: Machine is offline / bad network, can't pull the Docker image?**
The first `airbot_fsm` run pulls the image automatically from Aliyun (~685 MB, usually fast within China). For offline machines, export it on a machine that already has the image, then copy and import:

```bash
# export on the machine with the image
docker save registry.cn-shanghai.aliyuncs.com/discover-robotics/airbot-runtime:5.1.6 \
    -o airbot-runtime-5.1.6.tar

# import on the target machine (copy the tar via USB drive / LAN)
docker load -i airbot-runtime-5.1.6.tar
```
