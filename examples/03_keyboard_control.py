"""
示例 03: 键盘控制机械臂 —— 末端平移/旋转、夹爪开合、一键回零

!!! 机械臂会真实运动,运行前请确认周围没有障碍物和人 !!!

原理: SERVO_CART_TWIST 模式(末端速度伺服)。按住按键 = 沿该方向运动,
松开按键 = 停止(伺服模式需要连续指令,没有新指令机械臂就停下,天然安全)。

按键说明 (末端坐标基于机械臂基座系: x 前, y 左, z 上):
    w / s   : 末端沿 x 前进 / 后退
    a / d   : 末端沿 y 向左 / 向右
    q / e   : 末端沿 z 上升 / 下降
    u / o   : 绕 x 翻滚 roll- / roll+
    i / k   : 绕 y 俯仰 pitch+ / pitch-
    j / l   : 绕 z 偏航 yaw+ / yaw-
    [ / ]   : 夹爪 闭合 / 张开
    h       : 一键回零点 (回到全 0 关节角)
    Enter   : 切换 慢速 / 默认速度
    x / ESC : 退出

用法:
    python 03_keyboard_control.py              # 默认右主动臂 (50050)
    python 03_keyboard_control.py -p 50052     # 左主动臂

说明: 键盘一次只控制一条臂(-p 选择)。双臂同时控制见 05_dual_arm.py,
双臂同时遥操作见 04_teleop.py --side both。
"""
import argparse
import curses
import logging
import time

from airbot_py.arm import AIRBOTArm, RobotMode, SpeedProfile

# curses 界面下不要让 SDK 日志刷屏
logging.getLogger().setLevel(logging.WARNING)

ZERO_JOINT = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
GRIPPER_OPEN = 0.07
GRIPPER_CLOSE = 0.00

# 速度指令幅值。实际速度由 SpeedProfile 限幅, 这里给一个饱和值即可
# (与官方 airbot_examples/task_kbd_ctrl.py 的取值一致)
SPEED = 10.0

HELP_LINES = [
    "AirBot Play 键盘控制  (按住移动, 松开停止)",
    "-------------------------------------------",
    " w/s: x 前/后    a/d: y 左/右    q/e: z 升/降",
    " u/o: roll-/+    i/k: pitch+/-   j/l: yaw+/-",
    " [ : 夹爪闭合    ] : 夹爪张开",
    " h : 一键回零    Enter: 切换慢速/默认速度",
    " x / ESC : 退出",
    "-------------------------------------------",
]

# 键 -> (线速度方向, 角速度方向)
TWIST_KEYS = {
    ord("w"): ([+1, 0, 0], [0, 0, 0]),
    ord("s"): ([-1, 0, 0], [0, 0, 0]),
    ord("a"): ([0, +1, 0], [0, 0, 0]),
    ord("d"): ([0, -1, 0], [0, 0, 0]),
    ord("q"): ([0, 0, +1], [0, 0, 0]),
    ord("e"): ([0, 0, -1], [0, 0, 0]),
    ord("u"): ([0, 0, 0], [-1, 0, 0]),
    ord("o"): ([0, 0, 0], [+1, 0, 0]),
    ord("i"): ([0, 0, 0], [0, +1, 0]),
    ord("k"): ([0, 0, 0], [0, -1, 0]),
    ord("j"): ([0, 0, 0], [0, 0, +1]),
    ord("l"): ([0, 0, 0], [0, 0, -1]),
}


def main(stdscr, robot: AIRBOTArm):
    stdscr.nodelay(True)  # getch 非阻塞
    curses.curs_set(0)

    speed_profile = SpeedProfile.SLOW
    robot.switch_mode(RobotMode.SERVO_CART_TWIST)
    robot.set_speed_profile(speed_profile)

    status = "就绪"
    last_pose_update = 0.0
    pose_str = ""

    while True:
        # ---- 刷新界面 ----
        stdscr.erase()
        for i, line in enumerate(HELP_LINES):
            stdscr.addstr(i, 0, line)
        profile_name = "慢速(SLOW)" if speed_profile == SpeedProfile.SLOW else "默认(DEFAULT)"
        stdscr.addstr(len(HELP_LINES), 0, f" 速度档位: {profile_name}")
        stdscr.addstr(len(HELP_LINES) + 1, 0, f" 状态    : {status}")
        stdscr.addstr(len(HELP_LINES) + 2, 0, f" 末端    : {pose_str}")
        stdscr.refresh()

        # 末端位置 2Hz 更新一次(避免频繁查询)
        now = time.time()
        if now - last_pose_update > 0.5:
            pose = robot.get_end_pose()
            if pose:
                p = pose[0]
                pose_str = f"x={p[0]:+.3f}  y={p[1]:+.3f}  z={p[2]:+.3f} (m)"
            last_pose_update = now

        key = stdscr.getch()
        if key == -1:
            time.sleep(0.01)
            continue

        # ---- 退出 ----
        if key in (ord("x"), 27):  # 27 = ESC
            break

        # ---- 速度档位切换 ----
        elif key in (ord("\n"), curses.KEY_ENTER):
            speed_profile = (SpeedProfile.DEFAULT
                             if speed_profile == SpeedProfile.SLOW
                             else SpeedProfile.SLOW)
            robot.set_speed_profile(speed_profile)
            status = f"切换速度档位 -> {speed_profile.name}"

        # ---- 末端速度伺服 ----
        elif key in TWIST_KEYS:
            lin, ang = TWIST_KEYS[key]
            robot.servo_cart_twist([
                [v * SPEED for v in lin],
                [v * SPEED for v in ang],
            ])
            status = f"twist  lin={lin}  ang={ang}"

        # ---- 夹爪 ----
        elif key == ord("["):
            robot.servo_eef_pos([GRIPPER_CLOSE])
            status = "夹爪闭合"
        elif key == ord("]"):
            robot.servo_eef_pos([GRIPPER_OPEN])
            status = "夹爪张开"

        # ---- 一键回零 ----
        elif key == ord("h"):
            status = "回零中... (请等待)"
            stdscr.addstr(len(HELP_LINES) + 1, 0, f" 状态    : {status}")
            stdscr.refresh()
            robot.switch_mode(RobotMode.PLANNING_POS)
            robot.move_to_joint_pos(ZERO_JOINT, blocking=True)
            time.sleep(0.5)
            robot.switch_mode(RobotMode.SERVO_CART_TWIST)
            status = "回零完成, 已恢复键盘控制"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="键盘控制示例(会真实运动!)")
    parser.add_argument("-u", "--url", type=str, default="localhost")
    parser.add_argument("-p", "--port", type=int, default=50050,
                        help="gRPC 端口 (默认 50050 = 右主动臂)")
    args = parser.parse_args()

    print("\x1b[1;33m[警告] 机械臂即将可被键盘控制,请确认周围无障碍物、无人!\x1b[0m")
    input("\x1b[1;35m按回车开始...\x1b[0m")

    robot = AIRBOTArm(url=args.url, port=args.port)
    if not robot.connect():
        print(f"[!] 连接失败 ({args.url}:{args.port}),请确认 airbot_fsm 已启动")
        raise SystemExit(1)

    try:
        curses.wrapper(main, robot)
    finally:
        # 退出时恢复安全状态
        robot.set_speed_profile(SpeedProfile.DEFAULT)
        robot.switch_mode(RobotMode.PLANNING_POS)
        robot.disconnect()
        print("已退出键盘控制")
