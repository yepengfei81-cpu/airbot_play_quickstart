"""
示例 01: 读取机械臂状态(只读,不会产生任何运动)

用来验证环境配置和通信是否正常。建议拿到机械臂后第一个跑这个。

用法:
    python 01_read_state.py                # 默认连右主动臂 (50050)
    python 01_read_state.py -p 50052       # 连左主动臂
    python 01_read_state.py -p 50051       # 连右遥操作臂(无动力)
    python 01_read_state.py -p 50050 -w    # 10Hz 持续打印关节角
"""
import argparse
import time

from airbot_py.arm import AIRBOTArm


def main():
    parser = argparse.ArgumentParser(description="读取机械臂状态(只读)")
    parser.add_argument("-u", "--url", type=str, default="localhost",
                        help="gRPC 服务地址 (默认 localhost)")
    parser.add_argument("-p", "--port", type=int, default=50050,
                        help="gRPC 端口 (默认 50050 = 右主动臂)")
    parser.add_argument("-w", "--watch", action="store_true",
                        help="持续以 10Hz 打印关节角 (Ctrl+C 退出)")
    args = parser.parse_args()

    arm = AIRBOTArm(url=args.url, port=args.port)
    if not arm.connect():
        print(f"[!] 连接失败 ({args.url}:{args.port})")
        print("    请确认对应的 airbot_fsm 已启动且端口正确")
        return

    try:
        print("=" * 55)
        print(f"已连接 {args.url}:{args.port}")

        info = arm.get_product_info()
        if info:
            print("-" * 55)
            for k, v in info.items():
                print(f"  {k}: {v}")

        print("-" * 55)
        print(f"  服务状态 : {arm.get_state()}")
        print(f"  控制模式 : {arm.get_control_mode()}")

        q = arm.get_joint_pos()
        pose = arm.get_end_pose()
        eef = arm.get_eef_pos()
        if q:
            print(f"  关节角(rad): {[f'{v:+.4f}' for v in q]}")
        if pose:
            print(f"  末端位置(m): {[f'{v:+.4f}' for v in pose[0]]}")
            print(f"  末端四元数 : {[f'{v:+.4f}' for v in pose[1]]}  (x,y,z,w)")
        if eef:
            print(f"  夹爪位置   : {eef[0]:.4f}")
        print("=" * 55)

        if args.watch:
            print("\n持续打印关节角 (Ctrl+C 退出):")
            while True:
                q = arm.get_joint_pos()
                if q:
                    print(f"\r  {[f'{v:+.3f}' for v in q]}   ", end="", flush=True)
                time.sleep(0.1)

    except KeyboardInterrupt:
        print("\n退出")
    finally:
        arm.disconnect()


if __name__ == "__main__":
    main()
