# AirBot Play 快速上手指南

**中文** | [English](README_EN.md)

实验室 AirBot Play 机械臂的最小上手仓库:从一台全新的 Ubuntu 电脑开始,配好环境、启动机械臂、跑通键盘控制和主从遥操作。

```
airbot_play_quickstart/
├── README.md                    # 本文档(中文)
├── README_EN.md                 # English version
├── requirements.txt             # pip 依赖(含本地 SDK wheel)
├── play_sdk.py                  # 高层封装: 单臂/双臂 + RealSense 相机(可选)
├── installers/
│   ├── airbot-configure_5.1.6-1_all.deb   # CAN 配置 + airbot_fsm 启动脚本
│   └── airbot_py-5.1.6-py3-none-any.whl   # Python SDK(自包含, 含 gRPC 代码)
└── examples/
    ├── 01_read_state.py         # 读取状态(只读, 用于验证环境)
    ├── 02_basic_moves.py        # 回零 / 关节运动 / 末端运动 / 夹爪
    ├── 03_keyboard_control.py   # 键盘控制末端移动 + 一键回零
    ├── 04_teleop.py             # 主从遥操作: 单侧或双臂同时(--side both)
    ├── 05_dual_arm.py           # 双臂同时控制(play_sdk 双臂模式)
    └── 06_cameras.py            # 相机测试: 枚举/抓帧/预览(不控制机械臂)
```

---

## 1. 硬件与端口约定

每条机械臂通过一个 USB2CAN 适配器接到电脑,每条臂对应一个 CAN 口和一个 gRPC 端口。**实验室统一约定如下,请不要随意更改:**

| 机械臂 | CAN 口 | gRPC 端口 | 启动命令 |
|---|---|---|---|
| 右主动臂(有电机) | can0 | 50050 | `airbot_fsm -i can0 -p 50050` |
| 右示教臂(无动力, 遥操作用) | can1 | 50051 | `airbot_fsm -i can1 -p 50051` |
| 左主动臂(有电机) | can2 | 50052 | `airbot_fsm -i can2 -p 50052` |
| 左示教臂(无动力, 遥操作用) | can3 | 50053 | `airbot_fsm -i can3 -p 50053` |

记法:**can 编号 = 端口末位数字**,主动臂是偶数(0/2),示教臂是奇数(1/3);右侧在前(0/1),左侧在后(2/3)。

> **CAN 口按 USB 插入顺序命名:第一个插入的就是 can0,第二个是 can1,依次类推。** 所以请严格按 右主动臂 → 右示教臂 → 左主动臂 → 左示教臂 的顺序逐个插入 USB 线,插一个用 `ip -br link | grep can` 确认一个,再插下一个。

### 相机 SN 约定

实验室三个 RealSense 相机的序列号固定如下(写代码时直接用):

| 相机 | 序列号 (SN) |
|---|---|
| 头部(环境)相机 | `230422271972` |
| 右腕相机 | `230422271433` |
| 左腕相机 | `218622271178` |

只控制机械臂不需要相机;用相机时先 `pip install numpy pyrealsense2`,用法见 5.2 节。

---

## 2. 环境配置(新电脑从零开始)

系统要求:Ubuntu 20.04 / 22.04,有 sudo 权限,能联网。

> 两个厂商私有安装包(deb 和 SDK wheel)**本仓库 `installers/` 已自带**,不用另外找;其余依赖(Docker、Python、pip 包、机械臂 Docker 镜像)都从公网自动获取。也就是说:**拿到这个仓库 + 能联网,就能配完整个环境**。离线机器见 FAQ 最后一条。

### 2.1 安装 Docker

`airbot_fsm` 的底层驱动跑在 Docker 容器里(镜像在阿里云上海源,国内拉取没问题):

```bash
sudo apt update
sudo apt install -y docker.io
sudo systemctl enable --now docker

# 让当前用户免 sudo 使用 docker(重新登录或 newgrp 后生效)
sudo usermod -aG docker $USER
newgrp docker
```

### 2.2 安装 airbot-configure(CAN 配置 + 启动脚本)

```bash
cd airbot_play_quickstart
sudo apt install -y ./installers/airbot-configure_5.1.6-1_all.deb
```

装完后系统会有:
- udev 规则:USB2CAN 插入时自动以 1Mbps 拉起 canX 接口
- `/usr/local/bin/airbot_fsm`:机械臂驱动启动脚本
- `can-utils`(candump 等调试工具)

### 2.3 Python 环境 + SDK

推荐用 conda(venv 也可以),Python 3.10 及以上:

```bash
conda create -n airbot python=3.10 -y
conda activate airbot

cd airbot_play_quickstart
pip install -r requirements.txt        # 会安装 installers/ 下的本地 SDK wheel
```

验证安装:

```bash
python -c "from airbot_py.arm import AIRBOTArm; print('SDK OK')"
```

> 如果要用 `play_sdk.py` 的 RealSense 相机功能,再装:`pip install numpy pyrealsense2 opencv-python`。只控制机械臂不需要。

---

## 3. 启动机械臂

### airbot_fsm 是什么(架构一图流)

`airbot_fsm` 是一个几行的 shell 脚本,作用是在**你的电脑上**启动一个 Docker 容器,里面跑机械臂的完整驱动(ROS2 + 状态机 + 运动规划 + gRPC 服务)。机械臂本体没有电脑、不跑 Docker,只有认 CAN 报文的电机驱动器:

```
你的 Python 代码 (airbot_py SDK / play_sdk)
        │  gRPC (localhost:5005x)
        ▼
airbot_fsm = 电脑上的一个 Docker 容器 (机械臂的"大脑")
        │  USB2CAN 适配器 (canX)
        ▼
机械臂本体 (电机驱动器, 机械臂的"手脚")
```

一条臂一个容器:跑 4 条臂 = 电脑上同时有 4 个容器,各自监听自己的端口、绑定自己的 CAN 口。容器在 `Ctrl+C` 退出时自动删除。**首次运行会自动从阿里云拉取镜像(约 685MB)**,之后都用本地缓存,秒启动。

### 启动步骤

1. 机械臂上电,USB2CAN 按约定顺序插入电脑;
2. 确认 CAN 口都在:

   ```bash
   ip -br link | grep can
   # 应看到 can0 ~ can3 状态为 UP/UNKNOWN
   ```

3. **每条臂开一个终端**,按约定启动(第一次运行会自动拉取 Docker 镜像,耐心等待):

   ```bash
   airbot_fsm -i can0 -p 50050    # 右主动臂
   airbot_fsm -i can1 -p 50051    # 右示教臂
   airbot_fsm -i can2 -p 50052    # 左主动臂
   airbot_fsm -i can3 -p 50053    # 左示教臂
   ```

   只用某一条臂就只启动那一条。等日志显示状态进入 `IDLE` 后,SDK 才能连接控制。

   > `airbot_fsm` 会在**当前目录**下生成 `airbot_logs/` 日志文件夹,建议固定在某个目录(比如 `~/airbot_logs_home`)下运行。

4. 用完后在对应终端 `Ctrl+C` 退出即可。

---

## 4. 快速上手(examples)

单臂/双臂都支持,按需选择:

| 想做什么 | 用哪个脚本 |
|---|---|
| 单独控制右臂 / 左臂 | `01`~`03`,加 `-p 50050` / `-p 50052` |
| 单独遥操作右侧 / 左侧 | `04`,默认右侧 / `--side left` |
| 双臂同时遥操作 | `04 --side both` |
| 双臂同时程序控制 | `05`(或直接用 `play_sdk` 双臂模式) |
| 测试相机 | `06`(机械臂不上电也能跑) |

```bash
conda activate airbot
cd airbot_play_quickstart/examples
```

### 4.0 新人测试顺序(按风险从低到高,每一步通过再进下一步)

**所有会动的脚本运行前请确认机械臂周围没有障碍物和人,手放在急停上!**

| 阶段 | 做什么 | 命令 | 风险 |
|---|---|---|---|
| 1 | 示教臂只读:验证整条链路(deb/Docker/gRPC/SDK) | `01_read_state.py -p 50051`,再加 `-w` 用手扳臂看数值变化 | 零(示教臂没电机) |
| 2 | 主动臂只读 | `01_read_state.py` | 零(只读) |
| 3 | 第一次运动:回零 → 完整基础运动 | `02_basic_moves.py --zero-only`,再跑完整版 | 低(慢速+每步确认) |
| 4 | 键盘控制:小步点按试方向 → `h` 回零 → `x` 退出 | `03_keyboard_control.py` | 中(按住动松开停) |
| 5 | 右侧遥操作:先故意让主从姿态差大,验证对齐保护 | `04_teleop.py` | 中 |
| 6 | 左臂复测阶段 2~5 | 加 `-p 50052` / `--side left` | 中 |
| 7 | 双臂:同时控制 → 同时遥操作 | `05_dual_arm.py`,`04_teleop.py --side both` | 中 |
| 8 | 相机:枚举 → 抓帧确认画面 | `06_cameras.py --list`,再 `06_cameras.py` | 零(不控臂) |

> 阶段 4 的键盘控制必须在真终端里跑(curses 界面),不要在 IDE 的调试面板里运行。

### 4.1 读取状态(不会动,验证通信)

```bash
python 01_read_state.py              # 右主动臂 50050
python 01_read_state.py -p 50051     # 右示教臂
python 01_read_state.py -w           # 持续打印关节角, 用手扳示教臂看数值变化
```

### 4.2 基础运动:回零 / 关节 / 末端 / 夹爪

```bash
python 02_basic_moves.py             # 每步都要按回车确认, 全程慢速
python 02_basic_moves.py --zero-only # 只回零点
```

### 4.3 键盘控制

```bash
python 03_keyboard_control.py        # 默认控制右主动臂 50050
```

| 按键 | 功能 |
|---|---|
| `w` / `s` | 末端沿 x 前进 / 后退 |
| `a` / `d` | 末端沿 y 向左 / 向右 |
| `q` / `e` | 末端沿 z 上升 / 下降 |
| `u` `o` / `i` `k` / `j` `l` | 末端 roll / pitch / yaw |
| `[` / `]` | 夹爪闭合 / 张开 |
| `h` | **一键回零点** |
| `Enter` | 切换慢速 / 默认速度 |
| `x` 或 `ESC` | 退出 |

按住按键移动、松开即停(伺服模式没有新指令就停止,天然安全)。

### 4.4 主从遥操作(单侧 / 双臂)

拖动无动力示教臂,主动臂 100Hz 实时跟随(含夹爪):

```bash
python 04_teleop.py                # 右侧: 示教臂 50051 -> 主动臂 50050
python 04_teleop.py --side left    # 左侧: 示教臂 50053 -> 主动臂 50052
python 04_teleop.py --side both    # 双臂同时遥操作(需 4 个 airbot_fsm 都已启动)
```

启动时如果主从姿态差太大,会先提示确认、再慢速对齐,避免主动臂突然跳变。

### 4.5 双臂同时控制

用 `play_sdk.PlayRealRobot` 一个对象管两条主动臂,演示双臂同时回零、运动、开合夹爪:

```bash
python 05_dual_arm.py              # 右 50050 + 左 50052, 每步回车确认
```

### 4.6 相机测试

不控制机械臂,机械臂不上电也能跑。需要先 `pip install numpy pyrealsense2 opencv-python`:

```bash
python 06_cameras.py --list    # 枚举接入的相机, 标注对应约定名称(head/right_wrist/left_wrist)
python 06_cameras.py           # 逐个抓一帧存 jpg(彩色+深度可视化), 打开图片确认画面
python 06_cameras.py --show    # 实时预览(需图形界面, q 退出)
```

抓帧模式逐个打开相机,避免多路同开挤爆 USB 带宽;没接的相机会自动跳过并提示。

---

## 5. SDK 速查

### 5.1 底层 SDK:`airbot_py.arm.AIRBOTArm`

```python
from airbot_py.arm import AIRBOTArm, RobotMode, SpeedProfile

arm = AIRBOTArm(url="localhost", port=50050)
arm.connect()

# --- 规划模式: 发一个目标, 自动规划路径执行(最常用、最安全) ---
arm.switch_mode(RobotMode.PLANNING_POS)
arm.set_speed_profile(SpeedProfile.SLOW)          # SLOW / DEFAULT / FAST
arm.move_to_joint_pos([0, 0, 0, 0, 0, 0])         # 关节角(rad), 即回零
arm.move_to_cart_pose([[0.3, 0, 0.25], [0, 0, 0, 1]])  # [[x,y,z],[qx,qy,qz,qw]]
arm.move_eef_pos(0.07)                            # 夹爪宽度(m), 0=闭合 0.07=全开

# --- 伺服模式: 高频连续发指令, 用于遥操作/实时控制 ---
arm.switch_mode(RobotMode.SERVO_JOINT_POS)
arm.servo_joint_pos([...])                        # 需以 ~100Hz 连续调用

# --- 读状态(任何模式下都可以) ---
q    = arm.get_joint_pos()     # 6 个关节角(rad)
pose = arm.get_end_pose()      # [[x,y,z], [qx,qy,qz,qw]]
eef  = arm.get_eef_pos()       # 夹爪位置

# --- 重力补偿: 断开控制, 可以用手拖动机械臂 ---
arm.switch_mode(RobotMode.GRAVITY_COMP)

arm.disconnect()
```

常用控制模式(`RobotMode`):

| 模式 | 说明 |
|---|---|
| `PLANNING_POS` | 规划模式:发单个目标(关节角或末端位姿),自动规划并执行。**默认用这个** |
| `PLANNING_WAYPOINTS` / `PLANNING_WAYPOINTS_PATH` | 规划模式:多路点连续执行 |
| `SERVO_JOINT_POS` / `SERVO_CART_POSE` | 伺服模式:高频跟踪关节角 / 末端位姿,需连续发指令 |
| `SERVO_JOINT_VEL` / `SERVO_CART_TWIST` | 伺服模式:关节速度 / 末端速度,停发指令即停 |
| `GRAVITY_COMP` | 重力补偿:机械臂可被手拖动,不响应运动指令 |

> SDK 里还自带官方示例,装好 wheel 后可直接运行命令:`arm_kbd_ctrl`、`arm_follow`、`arm_joint_state` 等(源码见 site-packages 的 `airbot_examples/`)。

### 5.2 高层封装:`play_sdk.PlayRealRobot`

在仓库根目录下使用(或把 `play_sdk.py` 拷到你的项目里),适合双臂 + 相机的完整场景:

```python
from play_sdk import PlayRealRobot

# 单臂
with PlayRealRobot(port=50050, enable_cameras=False) as robot:
    robot.reset_to_zero()                     # 回零
    robot.set_end_pose([0.3, 0, 0.25], [0, 0, 0, 1])
    robot.open_gripper()

# 双臂 + 相机(相机需要 pip install numpy pyrealsense2; SN 是实验室约定值)
with PlayRealRobot(left_port=50052, right_port=50050,
                   head_camera_serial="230422271972",
                   right_wrist_camera_serial="230422271433",
                   left_wrist_camera_serial="218622271178") as robot:
    robot.left.set_joint_positions([0]*6)     # 左臂回零
    robot.right.close_gripper()               # 右臂闭爪
    color, depth = next(robot.head_camera)    # 读头部相机一帧
    color, depth = next(robot.right_wrist_camera)
```

---

## 6. 安全须知

1. **急停优先**:上电操作时,确保急停按钮在手边;
2. **首次必用慢速**:跑任何新代码先 `SpeedProfile.SLOW`,确认轨迹符合预期再提速;
3. **保持工作空间干净**:机械臂运动范围内不要有人、显示器、水杯;
4. `FAST` 档位官方标注为实验性,可能超速造成损坏,非遥操作场景不要用;
5. 伺服模式(SERVO_*)下发的目标不会做全局规划,大幅度目标跳变会导致机械臂猛甩——遥操作前务必先对齐姿态(参考 `04_teleop.py`);
6. 程序退出前把机械臂切回 `PLANNING_POS` + `DEFAULT` 速度(本仓库示例都已处理)。

---

## 7. 常见问题(FAQ)

**Q: `ip -br link` 里看不到 can 口?**
拔插 USB2CAN,再看 `dmesg | tail`。确认已安装 airbot-configure deb(udev 规则在 `/etc/udev/rules.d/90-usb-can.rules`)。仍不行可手动拉起:`sudo /usr/local/bin/can_add.sh can0`。

**Q: can 口和物理机械臂对不上号?**
canX 按 USB 插入顺序分配。按约定顺序(右主动 → 右示教 → 左主动 → 左示教)逐个插;或者一次只启动一条臂,用 `01_read_state.py -w` 边扳臂边看数据确认。要永久绑定用 `sudo airbot_bind_device`。

**Q: `airbot_fsm` 报 docker 权限错误?**
`sudo usermod -aG docker $USER`,然后重新登录(或 `newgrp docker`)。

**Q: SDK `connect()` 返回 False?**
逐项检查:① 对应 `airbot_fsm` 终端是否在跑、状态是否 `IDLE`;② 端口号是否和启动时的 `-p` 一致;③ 是否有别的程序占用了这条臂。

**Q: 指令发了机械臂不动,也不报错?**
八成是模式不对:规划类指令(`move_to_*`)只在 `PLANNING_*` 模式下生效,伺服类指令(`servo_*`)只在对应 `SERVO_*` 模式下生效。先 `arm.get_control_mode()` 看当前模式,再 `switch_mode` 切换。

**Q: 无动力示教臂能"控制"吗?**
不能,它没有电机,只能读状态(关节角、夹爪扳机)。它的作用就是给主动臂当遥操作输入,见 `04_teleop.py`。

**Q: 想升级/重装 SDK?**
`pip install --force-reinstall installers/airbot_py-5.1.6-py3-none-any.whl`。新版本 wheel 找机械臂厂商(Discover Robotics)要,deb 和 wheel 版本要配套(当前都是 5.1.6)。

**Q: 电脑离线/网络不好,Docker 镜像拉不下来?**
`airbot_fsm` 首次运行会自动从阿里云拉取镜像(约 685MB,国内一般很快)。离线场景可以在一台有网且已拉好镜像的电脑上导出,再拷到目标机器导入:

```bash
# 有网的机器上导出
docker save registry.cn-shanghai.aliyuncs.com/discover-robotics/airbot-runtime:5.1.6 \
    -o airbot-runtime-5.1.6.tar

# 目标机器上导入(tar 用 U 盘/内网拷过去)
docker load -i airbot-runtime-5.1.6.tar
```
