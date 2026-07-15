"""
示例 04: 主从遥操作 —— 拖动无动力示教臂,主动臂实时跟随

!!! 主动臂会实时跟随示教臂运动,启动前请确认周围没有障碍物和人 !!!

原理:
  1. 以 100Hz 读取示教臂(lead, 无动力)的关节角
  2. 主动臂(follow)在 SERVO_JOINT_POS 模式下实时跟随
  3. 启动时如果两臂姿态差太大,会先用规划模式(慢速)对齐,避免跳变

端口约定 (详见 README):
  右侧: 主动臂 50050  <-  示教臂 50051
  左侧: 主动臂 50052  <-  示教臂 50053

用法:
    python 04_teleop.py                                   # 右侧: 50051 -> 50050
    python 04_teleop.py --lead-port 50053 --follow-port 50052   # 左侧
    python 04_teleop.py --no-gripper                      # 不跟随夹爪
    Ctrl+C 停止
"""
import argparse
import time

from airbot_py.arm import AIRBOTArm, RobotMode, SpeedProfile

TELEOP_HZ = 100


def main():
    parser = argparse.ArgumentParser(description="主从遥操作示例(会真实运动!)")
    parser.add_argument("--lead-url", type=str, default="localhost")
    parser.add_argument("--follow-url", type=str, default="localhost")
    parser.add_argument("--lead-port", type=int, default=50051,
                        help="示教臂(无动力)端口, 默认 50051 = 右示教臂")
    parser.add_argument("--follow-port", type=int, default=50050,
                        help="主动臂端口, 默认 50050 = 右主动臂")
    parser.add_argument("--no-gripper", action="store_true",
                        help="不跟随夹爪开合")
    args = parser.parse_args()

    if args.lead_port == args.follow_port and args.lead_url == args.follow_url:
        raise ValueError("示教臂和主动臂不能是同一个端口!")

    print("\x1b[1;33m[警告] 主动臂即将跟随示教臂运动,请确认周围无障碍物、无人!\x1b[0m")

    lead = AIRBOTArm(url=args.lead_url, port=args.lead_port)
    follow = AIRBOTArm(url=args.follow_url, port=args.follow_port)

    if not lead.connect():
        print(f"[!] 示教臂连接失败 ({args.lead_url}:{args.lead_port})")
        return
    if not follow.connect():
        print(f"[!] 主动臂连接失败 ({args.follow_url}:{args.follow_port})")
        lead.disconnect()
        return

    try:
        lead_q = lead.get_joint_pos()
        follow_q = follow.get_joint_pos()
        if lead_q is None or follow_q is None:
            print("[!] 无法读取关节角,退出")
            return

        # ---- 起始对齐: 两臂姿态差太大时, 先慢速规划到示教臂当前姿态 ----
        diff = sum(abs(i - j) for i, j in zip(lead_q, follow_q))
        if diff > 0.1:
            print(f"两臂姿态差 {diff:.2f} rad, 主动臂先慢速对齐到示教臂姿态...")
            input(">>> 确认主动臂运动路径无障碍后按回车 ")
            follow.switch_mode(RobotMode.PLANNING_POS)
            follow.set_speed_profile(SpeedProfile.SLOW)
            follow.move_to_joint_pos(lead.get_joint_pos(), blocking=True)
            time.sleep(0.5)

        # ---- 开始跟随 ----
        follow.switch_mode(RobotMode.SERVO_JOINT_POS)
        follow.set_speed_profile(SpeedProfile.FAST)
        print(f"遥操作已启动 ({TELEOP_HZ}Hz), 拖动示教臂即可控制主动臂, Ctrl+C 停止")

        dt = 1.0 / TELEOP_HZ
        while True:
            q = lead.get_joint_pos()
            if q is not None:
                follow.servo_joint_pos(q)
            if not args.no_gripper:
                eef = lead.get_eef_pos()
                if eef:
                    follow.servo_eef_pos(eef)
            time.sleep(dt)

    except KeyboardInterrupt:
        print("\n停止遥操作")
    finally:
        # 恢复安全状态: 回到规划模式 + 默认速度
        follow.set_speed_profile(SpeedProfile.DEFAULT)
        follow.switch_mode(RobotMode.PLANNING_POS)
        follow.disconnect()
        lead.disconnect()
        print("已退出")


if __name__ == "__main__":
    main()
