"""
示例 02: 基础运动 —— 回零 / 关节运动 / 末端运动 / 夹爪开合

!!! 机械臂会真实运动,运行前请确认周围没有障碍物和人 !!!

每一步执行前都会等待你按回车确认,随时 Ctrl+C 可中止。

用法:
    python 02_basic_moves.py               # 默认右主动臂 (50050)
    python 02_basic_moves.py -p 50052      # 左主动臂
    python 02_basic_moves.py --zero-only   # 只做回零,不做其他动作
"""
import argparse

from airbot_py.arm import AIRBOTArm, RobotMode, SpeedProfile

ZERO_JOINT = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
# 一个比较安全的演示姿态: 大臂抬起、小臂前伸
DEMO_JOINT = [0.0, -0.5, 0.5, 0.0, 0.0, 0.0]

GRIPPER_OPEN = 0.07   # 夹爪张开宽度 (m)
GRIPPER_CLOSE = 0.00


def confirm(msg: str):
    input(f"\n>>> {msg}  [回车继续 / Ctrl+C 中止] ")


def main():
    parser = argparse.ArgumentParser(description="基础运动示例(会真实运动!)")
    parser.add_argument("-u", "--url", type=str, default="localhost")
    parser.add_argument("-p", "--port", type=int, default=50050,
                        help="gRPC 端口 (默认 50050 = 右主动臂)")
    parser.add_argument("--zero-only", action="store_true",
                        help="只回零点,不执行其他演示动作")
    args = parser.parse_args()

    print("\x1b[1;33m[警告] 机械臂即将运动,请确认周围无障碍物、无人!\x1b[0m")

    arm = AIRBOTArm(url=args.url, port=args.port)
    if not arm.connect():
        print(f"[!] 连接失败 ({args.url}:{args.port}),请确认 airbot_fsm 已启动")
        return

    try:
        # 规划模式 + 慢速,最安全的运动方式
        arm.switch_mode(RobotMode.PLANNING_POS)
        arm.set_speed_profile(SpeedProfile.SLOW)

        q = arm.get_joint_pos()
        print(f"当前关节角: {[f'{v:+.3f}' for v in q]}")

        # ---- 1. 回零 ----
        confirm("步骤 1/4: 回零点 (所有关节回到 0)")
        ok = arm.move_to_joint_pos(ZERO_JOINT, blocking=True)
        print("  回零完成" if ok else "  [!] 回零失败")

        if args.zero_only:
            return

        # ---- 2. 关节空间运动 ----
        confirm(f"步骤 2/4: 关节运动到演示姿态 {DEMO_JOINT}")
        arm.move_to_joint_pos(DEMO_JOINT, blocking=True)
        print("  到位")

        # ---- 3. 末端笛卡尔运动: 在当前位置基础上抬高 3cm ----
        pose = arm.get_end_pose()
        if pose is not None:
            pos, quat = list(pose[0]), list(pose[1])
            print(f"  当前末端位置: {[f'{v:+.4f}' for v in pos]}")
            target = [pos[0], pos[1], pos[2] + 0.03]
            confirm("步骤 3/4: 末端沿 z 轴抬高 3cm (姿态不变)")
            ok = arm.move_to_cart_pose([target, quat], blocking=True)
            print("  到位" if ok else "  [!] 运动失败 (可能 IK 无解)")

        # ---- 4. 夹爪 ----
        confirm("步骤 4/4: 夹爪开合")
        arm.move_eef_pos(GRIPPER_OPEN, blocking=True)
        print("  夹爪已张开")
        arm.move_eef_pos(GRIPPER_CLOSE, blocking=True)
        print("  夹爪已闭合")
        arm.move_eef_pos(GRIPPER_OPEN, blocking=True)

        # ---- 结束回零 ----
        confirm("演示结束,回零点")
        arm.move_to_joint_pos(ZERO_JOINT, blocking=True)
        print("完成!")

    except KeyboardInterrupt:
        print("\n[中止] 保持当前位置退出 (机械臂在 PLANNING 模式下会自行停住)")
    finally:
        arm.set_speed_profile(SpeedProfile.DEFAULT)
        arm.disconnect()


if __name__ == "__main__":
    main()
