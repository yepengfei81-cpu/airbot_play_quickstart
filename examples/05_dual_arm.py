"""
示例 05: 双臂同时控制 —— 用 play_sdk.PlayRealRobot 一个对象管两条主动臂

!!! 两条机械臂会同时运动,运行前请确认周围没有障碍物和人 !!!

每一步执行前都会等待你按回车确认,随时 Ctrl+C 可中止。

用法:
    python 05_dual_arm.py        # 右主动臂 50050 + 左主动臂 50052

说明:
  - robot.right / robot.left 分别是右/左臂的句柄, 接口一致
  - "同时运动"的写法: 第一条臂 blocking=False 发出后立刻发第二条,
    再等第二条 blocking=True 到位
  - 需要相机时给 PlayRealRobot 传 SN (实验室约定见 README), 并
    pip install numpy pyrealsense2
"""
import argparse
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import time

from play_sdk import PlayRealRobot

ZERO_JOINT = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
DEMO_JOINT = [0.0, -0.5, 0.5, 0.0, 0.0, 0.0]

# 实验室相机 SN 约定 (本示例不开相机, 列在这里供拷贝):
HEAD_CAMERA_SERIAL        = "230422271972"   # 头部(环境)相机
RIGHT_WRIST_CAMERA_SERIAL = "230422271433"   # 右腕相机
LEFT_WRIST_CAMERA_SERIAL  = "218622271178"   # 左腕相机


def confirm(msg: str):
    input(f"\n>>> {msg}  [回车继续 / Ctrl+C 中止] ")


def move_both(robot: PlayRealRobot, joint_q, desc: str):
    """两条臂同时运动到同一组关节角: 右臂非阻塞先发, 左臂阻塞等到位。"""
    print(f"  {desc} ...")
    robot.right.set_joint_positions(joint_q, blocking=False)
    robot.left.set_joint_positions(joint_q, blocking=True)
    time.sleep(0.5)   # 右臂非阻塞, 留一点余量等它到位
    print("  完成")


def main():
    parser = argparse.ArgumentParser(description="双臂同时控制示例(会真实运动!)")
    parser.add_argument("-u", "--url", type=str, default="localhost")
    parser.add_argument("--right-port", type=int, default=50050, help="右主动臂端口")
    parser.add_argument("--left-port", type=int, default=50052, help="左主动臂端口")
    args = parser.parse_args()

    print("\x1b[1;33m[警告] 两条机械臂即将同时运动,请确认周围无障碍物、无人!\x1b[0m")

    with PlayRealRobot(url=args.url,
                       left_port=args.left_port,
                       right_port=args.right_port,
                       enable_cameras=False) as robot:
        robot.set_speed_profile("slow")

        names, q = robot.get_joint_positions()
        print(f"当前双臂关节角: {[f'{v:+.3f}' for v in q]}")

        confirm("步骤 1/3: 双臂同时回零点")
        move_both(robot, ZERO_JOINT, "双臂回零")

        confirm(f"步骤 2/3: 双臂同时运动到演示姿态 {DEMO_JOINT}")
        move_both(robot, DEMO_JOINT, "双臂到演示姿态")

        confirm("步骤 3/3: 双臂夹爪同时开合")
        robot.open_gripper()
        time.sleep(1.0)
        robot.close_gripper()
        time.sleep(1.0)
        robot.open_gripper()

        confirm("演示结束, 双臂回零点")
        move_both(robot, ZERO_JOINT, "双臂回零")
        print("完成!")


if __name__ == "__main__":
    main()
