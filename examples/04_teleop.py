"""
示例 04: 主从遥操作 —— 拖动无动力示教臂,主动臂实时跟随

!!! 主动臂会实时跟随示教臂运动,启动前请确认周围没有障碍物和人 !!!

支持单侧或双臂同时遥操作:
    python 04_teleop.py                    # 右侧: 示教臂 50051 -> 主动臂 50050
    python 04_teleop.py --side left        # 左侧: 示教臂 50053 -> 主动臂 50052
    python 04_teleop.py --side both        # 双臂同时遥操作
    python 04_teleop.py --lead-port 50051 --follow-port 50050   # 自定义端口(单侧)
    python 04_teleop.py --no-gripper       # 不跟随夹爪
    Ctrl+C 停止

原理:
  1. 以 100Hz 读取示教臂(lead, 无动力)的关节角
  2. 主动臂(follow)在 SERVO_JOINT_POS 模式下实时跟随
  3. 启动时如果两臂姿态差太大,会先用规划模式(慢速)对齐,避免跳变

端口约定 (详见 README):
  右侧: 主动臂 50050  <-  示教臂 50051
  左侧: 主动臂 50052  <-  示教臂 50053
"""
import argparse
import time

from airbot_py.arm import AIRBOTArm, RobotMode, SpeedProfile

TELEOP_HZ = 100

# 实验室端口约定: side -> (示教臂 lead, 主动臂 follow)
PAIR_PORTS = {
    "right": (50051, 50050),
    "left":  (50053, 50052),
}


class TeleopPair:
    """一对 示教臂(lead) -> 主动臂(follow)。"""

    def __init__(self, name: str, url: str, lead_port: int, follow_port: int):
        self.name = name
        self.lead_port = lead_port
        self.follow_port = follow_port
        self.lead = AIRBOTArm(url=url, port=lead_port)
        self.follow = AIRBOTArm(url=url, port=follow_port)

    def connect(self) -> bool:
        if not self.lead.connect():
            print(f"[!] [{self.name}] 示教臂连接失败 (:{self.lead_port})")
            return False
        if not self.follow.connect():
            print(f"[!] [{self.name}] 主动臂连接失败 (:{self.follow_port})")
            self.lead.disconnect()
            return False
        print(f"[{self.name}] 已连接: 示教臂 :{self.lead_port} -> 主动臂 :{self.follow_port}")
        return True

    def align(self):
        """两臂姿态差太大时, 主动臂先慢速规划对齐到示教臂姿态, 避免伺服跳变。"""
        lead_q = self.lead.get_joint_pos()
        follow_q = self.follow.get_joint_pos()
        if lead_q is None or follow_q is None:
            raise RuntimeError(f"[{self.name}] 无法读取关节角")
        diff = sum(abs(i - j) for i, j in zip(lead_q, follow_q))
        if diff > 0.1:
            print(f"[{self.name}] 两臂姿态差 {diff:.2f} rad, 主动臂先慢速对齐...")
            input(f">>> 确认 [{self.name}] 主动臂运动路径无障碍后按回车 ")
            self.follow.switch_mode(RobotMode.PLANNING_POS)
            self.follow.set_speed_profile(SpeedProfile.SLOW)
            self.follow.move_to_joint_pos(self.lead.get_joint_pos(), blocking=True)
            time.sleep(0.5)

    def start_servo(self):
        self.follow.switch_mode(RobotMode.SERVO_JOINT_POS)
        self.follow.set_speed_profile(SpeedProfile.FAST)

    def step(self, with_gripper: bool):
        q = self.lead.get_joint_pos()
        if q is not None:
            self.follow.servo_joint_pos(q)
        if with_gripper:
            eef = self.lead.get_eef_pos()
            if eef:
                self.follow.servo_eef_pos(eef)

    def stop(self):
        try:
            self.follow.set_speed_profile(SpeedProfile.DEFAULT)
            self.follow.switch_mode(RobotMode.PLANNING_POS)
        finally:
            self.follow.disconnect()
            self.lead.disconnect()


def main():
    parser = argparse.ArgumentParser(description="主从遥操作示例(会真实运动!)")
    parser.add_argument("--side", choices=["right", "left", "both"], default="right",
                        help="遥操作哪一侧: right(默认) / left / both(双臂同时)")
    parser.add_argument("-u", "--url", type=str, default="localhost")
    parser.add_argument("--lead-port", type=int, default=None,
                        help="自定义示教臂端口(与 --follow-port 一起用, 覆盖 --side)")
    parser.add_argument("--follow-port", type=int, default=None,
                        help="自定义主动臂端口(与 --lead-port 一起用, 覆盖 --side)")
    parser.add_argument("--no-gripper", action="store_true",
                        help="不跟随夹爪开合")
    args = parser.parse_args()

    # 组装遥操作对: 自定义端口(单侧) 或 按约定 side
    if args.lead_port is not None or args.follow_port is not None:
        if args.lead_port is None or args.follow_port is None:
            raise SystemExit("--lead-port 和 --follow-port 必须同时指定")
        if args.lead_port == args.follow_port:
            raise SystemExit("示教臂和主动臂不能是同一个端口!")
        pairs = [TeleopPair("custom", args.url, args.lead_port, args.follow_port)]
    elif args.side == "both":
        pairs = [TeleopPair(s, args.url, *PAIR_PORTS[s]) for s in ("right", "left")]
    else:
        pairs = [TeleopPair(args.side, args.url, *PAIR_PORTS[args.side])]

    print("\x1b[1;33m[警告] 主动臂即将跟随示教臂运动,请确认周围无障碍物、无人!\x1b[0m")

    connected = []
    try:
        for p in pairs:
            if not p.connect():
                raise SystemExit(1)
            connected.append(p)

        for p in connected:
            p.align()
        for p in connected:
            p.start_servo()

        names = " + ".join(p.name for p in connected)
        print(f"遥操作已启动 [{names}] ({TELEOP_HZ}Hz), 拖动示教臂即可, Ctrl+C 停止")

        dt = 1.0 / TELEOP_HZ
        with_gripper = not args.no_gripper
        while True:
            t0 = time.monotonic()
            for p in connected:
                p.step(with_gripper)
            time.sleep(max(0.0, dt - (time.monotonic() - t0)))

    except KeyboardInterrupt:
        print("\n停止遥操作")
    finally:
        for p in connected:
            p.stop()
        print("已退出")


if __name__ == "__main__":
    main()
