#!/usr/bin/env python3
"""Wine 调试启动：只检查进程与可见窗口，不进行游戏内测试。

python3 tools/hoi4_debug.py                     # 沿用当前启用的 Mod
python3 tools/hoi4_debug.py --restart           # 重开游戏
python3 tools/hoi4_debug.py --restart --mod .   # 加载当前仓库
"""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time


STATE = Path.home() / ".local/state/hoi4-wine"
USER_DIR = STATE / "documents/Paradox Interactive/Hearts of Iron IV"
SERVICE = "hoi4-wine.service"


def run(*args):
    return subprocess.run(args, text=True, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, timeout=30)


def service_state():
    result = run("systemctl", "--user", "show", SERVICE,
                 "-p", "ActiveState", "-p", "MainPID")
    return dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)


def diagnostics():
    print(run("journalctl", "--user", "-u", SERVICE, "-n", "12", "--no-pager").stdout)
    for path in (STATE / "logs/hoi4-dxvk.log", USER_DIR / "logs/system.log",
                 USER_DIR / "logs/error.log"):
        if path.is_file():
            print(f"\n{path}（末尾 12 行）", flush=True)
            subprocess.run(["tail", "-n", "12", str(path)], check=False)


def enable_mod(directory):
    directory = directory.resolve()
    descriptor = directory / "descriptor.mod"
    if not descriptor.is_file():
        raise ValueError(f"找不到 {descriptor}")
    # Wine 的 Z: 映射宿主机根目录，不能直接写 Linux 绝对路径。
    text = re.sub(r'^\s*path\s*=.*$', '', descriptor.read_text(encoding="utf-8-sig"),
                  flags=re.MULTILINE)
    text += '\npath=' + json.dumps(f"Z:{directory}", ensure_ascii=False) + '\n'
    load_path = USER_DIR / "dlc_load.json"
    config = json.loads(load_path.read_text()) if load_path.exists() else {}
    config["enabled_mods"] = ["mod/vd_debug.mod"]
    config.setdefault("disabled_dlcs", [])
    if load_path.exists():
        shutil.copy2(load_path, load_path.with_suffix(".json.bak"))
    (USER_DIR / "mod").mkdir(parents=True, exist_ok=True)
    (USER_DIR / "mod/vd_debug.mod").write_text(text, encoding="utf-8")
    load_path.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8")
    print(f"已启用 Mod：{directory}")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--restart", action="store_true", help="重启已有游戏进程")
    parser.add_argument("--mod", type=Path, help="只启用指定 Mod 目录（保存原 dlc_load.json 为 .bak）")
    parser.add_argument("--timeout", type=int, default=180, help="等待窗口的总秒数（默认 180）")
    args = parser.parse_args()
    if args.timeout < 10:
        parser.error("--timeout 至少为 10 秒")
    for command in ("systemctl", "journalctl", "xdotool", "tail"):
        if not shutil.which(command):
            parser.error(f"缺少命令：{command}")
    if not os.environ.get("DISPLAY"):
        parser.error("请在图形桌面的终端中运行（需要 DISPLAY）")
    if run("systemctl", "--user", "cat", SERVICE).returncode:
        parser.error(f"需要已有的用户服务：{SERVICE}")

    current = service_state()
    if args.mod:
        if current.get("ActiveState") in ("active", "activating") and not args.restart:
            parser.error("切换正在运行的 Mod 请同时使用 --restart")
        enable_mod(args.mod)
    else:
        load_path = USER_DIR / "dlc_load.json"
        if load_path.exists():
            print("沿用启用的 Mod：", json.loads(load_path.read_text()).get("enabled_mods", []))

    # 只同步桌面连接信息，避免把终端/AppImage 的库路径带入 Wine 服务。
    desktop_vars = [name for name in ("DISPLAY", "XAUTHORITY", "WAYLAND_DISPLAY")
                    if name in os.environ]
    result = run("systemctl", "--user", "import-environment", *desktop_vars)
    if result.returncode:
        raise RuntimeError(result.stdout)
    result = run("systemctl", "--user", "restart" if args.restart else "start", SERVICE)
    if result.returncode:
        raise RuntimeError(result.stdout)
    print("等待游戏窗口（出现后观察 10 秒）……", flush=True)

    deadline = time.monotonic() + args.timeout
    visible_since = None
    while time.monotonic() < deadline:
        current = service_state()
        if current.get("ActiveState") not in ("active", "activating"):
            raise RuntimeError(f"游戏进程已退出：{current}")
        window = run("xdotool", "search", "--onlyvisible", "--name", r"^Hearts of Iron IV")
        if window.returncode == 0 and current.get("MainPID", "0") != "0":
            if visible_since is None:
                visible_since = time.monotonic()
            if time.monotonic() - visible_since >= 10:
                print(f"启动检查通过：PID={current['MainPID']}，窗口={window.stdout.splitlines()[0]}")
                print("游戏继续由 systemd 托管。此检查不代表已完成主菜单加载或游戏内测试。")
                print(f"游戏日志：{USER_DIR / 'logs'}")
                print(f"Wine 日志：{STATE / 'logs/hoi4-dxvk.log'}")
                return 0
        else:
            visible_since = None
        time.sleep(1)
    raise RuntimeError(f"等待窗口超时（{args.timeout} 秒）；保留游戏进程供排查")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n已停止检查；游戏仍由 systemd 托管。", file=sys.stderr)
        sys.exit(130)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"启动检查失败：{exc}", file=sys.stderr, flush=True)
        diagnostics()
        sys.exit(1)
