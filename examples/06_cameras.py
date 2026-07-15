"""
示例 06: 相机测试 —— 枚举 RealSense、按实验室 SN 约定抓帧/预览

只测相机,不控制机械臂,机械臂不上电也能跑。

需要额外依赖:
    pip install numpy pyrealsense2 opencv-python

用法:
    python 06_cameras.py --list     # 只枚举当前接入的相机, 标注对应的约定名称
    python 06_cameras.py            # 逐个打开检测到的约定相机, 各抓一帧存 jpg 到当前目录
    python 06_cameras.py --show     # 实时预览(需要图形界面, 按 q 退出)

说明: 抓帧模式是逐个相机打开->抓帧->关闭, 避免多路同开挤爆 USB 带宽;
预览模式会同时打开所有在线相机, 如果 USB 带宽不足报错, 就用默认抓帧模式。
"""
import argparse
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

try:
    import numpy as np
    import cv2
    import pyrealsense2 as rs
except ImportError as e:
    sys.exit(f"[!] 缺少依赖 ({e.name}), 请先: pip install numpy pyrealsense2 opencv-python")

from play_sdk import RealsenseCamera

# 实验室相机 SN 约定 (与 README 一致)
LAB_CAMERAS = {
    "head":        "230422271972",   # 头部(环境)相机
    "right_wrist": "230422271433",   # 右腕相机
    "left_wrist":  "218622271178",   # 左腕相机
}


def list_devices():
    """枚举接入的 RealSense, 返回 {sn: 设备名}。"""
    ctx = rs.context()
    found = {}
    for dev in ctx.query_devices():
        sn = dev.get_info(rs.camera_info.serial_number)
        found[sn] = dev.get_info(rs.camera_info.name)
    return found


def print_devices(found: dict):
    sn_to_name = {v: k for k, v in LAB_CAMERAS.items()}
    print(f"检测到 {len(found)} 个 RealSense:")
    for sn, model in found.items():
        label = sn_to_name.get(sn, "!! 不在实验室约定表里")
        print(f"  {model}  SN: {sn}  ->  {label}")
    missing = [f"{name}({sn})" for name, sn in LAB_CAMERAS.items() if sn not in found]
    if missing:
        print(f"未接入: {', '.join(missing)}")


def snapshot(found: dict):
    """逐个打开在线的约定相机, 各抓一帧保存 jpg。"""
    online = [(name, sn) for name, sn in LAB_CAMERAS.items() if sn in found]
    if not online:
        print("[!] 没有检测到任何约定相机")
        return
    for name, sn in online:
        print(f"\n--- 打开 {name} (SN {sn}) ---")
        cam = RealsenseCamera(serial_no=sn)
        try:
            color, depth = next(cam)
            if color is None:
                print(f"  [!] {name} 取帧失败")
                continue
            intr = cam.get_intrinsics()
            print(f"  彩色帧: {color.shape}  深度帧: {depth.shape if depth is not None else None}")
            print(f"  内参: fx={intr['fx']:.1f} fy={intr['fy']:.1f} "
                  f"cx={intr['cx']:.1f} cy={intr['cy']:.1f}")
            out = f"camera_{name}.jpg"
            cv2.imwrite(out, color)
            if depth is not None:
                depth_vis = cv2.applyColorMap(
                    cv2.convertScaleAbs(depth, alpha=0.06), cv2.COLORMAP_JET)
                cv2.imwrite(f"camera_{name}_depth.jpg", depth_vis)
            print(f"  已保存 {out} (+深度可视化), 打开图片确认画面正常")
        finally:
            cam.stop()
    print("\n抓帧测试完成")


def preview(found: dict):
    """同时打开所有在线约定相机, 实时预览。"""
    online = [(name, sn) for name, sn in LAB_CAMERAS.items() if sn in found]
    if not online:
        print("[!] 没有检测到任何约定相机")
        return
    cams = {}
    try:
        for name, sn in online:
            print(f"打开 {name} (SN {sn}) ...")
            cams[name] = RealsenseCamera(serial_no=sn)
        print("预览中, 按 q 退出")
        while True:
            views = []
            for name, cam in cams.items():
                color, _ = next(cam)
                if color is None:
                    continue
                im = cv2.resize(color, (480, 360))
                cv2.putText(im, name, (8, 26),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
                views.append(im)
            if views:
                cv2.imshow("Cameras [q=quit]", np.hstack(views))
            if (cv2.waitKey(1) & 0xFF) == ord('q'):
                break
    finally:
        for cam in cams.values():
            cam.stop()
        cv2.destroyAllWindows()


def main():
    parser = argparse.ArgumentParser(description="相机测试(不控制机械臂)")
    parser.add_argument("--list", action="store_true", help="只枚举相机")
    parser.add_argument("--show", action="store_true", help="实时预览(需图形界面)")
    args = parser.parse_args()

    found = list_devices()
    print_devices(found)
    if args.list:
        return
    if args.show:
        preview(found)
    else:
        snapshot(found)


if __name__ == "__main__":
    main()
