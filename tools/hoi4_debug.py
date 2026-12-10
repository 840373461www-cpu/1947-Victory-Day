#!/usr/bin/env python3
"""Wine 调试启动：只检查进程与可见窗口，不进行游戏内测试。

python3 tools/hoi4_debug.py                     # 沿用当前启用的 Mod
python3 tools/hoi4_debug.py --restart           # 重开游戏
python3 tools/hoi4_debug.py --restart --mod .   # 加载当前仓库
python3 tools/hoi4_debug.py --restart --mod . --headless  # 独立调试桌面
"""

import argparse
import secrets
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
DISPLAY_SERVICE = "hoi4-debug-display.service"
DESKTOP_SERVICE = "hoi4-debug-desktop.service"


def headless_desktop():
    """Keep game input on a private, authenticated X server."""
    local_xvfb = Path.home() / ".local/opt/hoi4-headless/usr/bin/Xvfb"
    executable = shutil.which("Xvfb")
    if not executable and local_xvfb.is_file():
        executable = str(local_xvfb)
    if not executable:
        raise RuntimeError("独立桌面需要 Xvfb（系统安装或 ~/.local/opt/hoi4-headless/usr/bin/Xvfb）")
    for command in ("xauth", "xdpyinfo", "xrandr", "openbox", "systemd-run"):
        if not shutil.which(command):
            raise RuntimeError(f"独立桌面缺少命令：{command}")
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
    auth = runtime / "hoi4-debug.Xauthority"
    display = ":99"
    active = run("systemctl", "--user", "is-active", DISPLAY_SERVICE).returncode == 0
    if not active:
        if Path("/tmp/.X11-unix/X99").exists():
            raise RuntimeError("显示 :99 已被其他 X 服务占用")
        auth.touch(mode=0o600, exist_ok=True)
        auth.chmod(0o600)
        result = run("xauth", "-f", str(auth), "add", display, ".", secrets.token_hex(16))
        if result.returncode:
            raise RuntimeError(result.stdout)
        result = run("systemd-run", "--user", "--unit", DISPLAY_SERVICE,
                     "--property=Restart=on-failure", "--collect", "--",
                     executable, display, "-screen", "0", "1920x1080x24",
                     "-auth", str(auth), "-nolisten", "tcp", "-noreset")
        if result.returncode:
            raise RuntimeError(result.stdout)
    os.environ.update(DISPLAY=display, XAUTHORITY=str(auth))
    os.environ.pop("WAYLAND_DISPLAY", None)
    deadline = time.monotonic() + 15
    while run("xdpyinfo", "-display", display).returncode:
        if time.monotonic() > deadline:
            raise RuntimeError("独立 X 服务未就绪")
        time.sleep(0.2)
    # Xvfb's default mode reports 0 Hz. DXGI divides by that refresh rate
    # during device creation, so give the private display a real timing.
    mode = "1920x1080_60"
    modes = run("xrandr", "--query")
    if mode not in modes.stdout:
        result = run("xrandr", "--newmode", mode, "148.5", "1920", "2008",
                     "2052", "2200", "1080", "1084", "1089", "1125",
                     "+hsync", "+vsync")
        if result.returncode:
            raise RuntimeError(result.stdout)
        result = run("xrandr", "--addmode", "screen", mode)
        if result.returncode:
            raise RuntimeError(result.stdout)
    result = run("xrandr", "--output", "screen", "--mode", mode)
    if result.returncode:
        raise RuntimeError(result.stdout)
    if run("systemctl", "--user", "is-active", DESKTOP_SERVICE).returncode:
        result = run("systemd-run", "--user", "--unit", DESKTOP_SERVICE,
                     "--property=Restart=on-failure", "--collect",
                     f"--setenv=DISPLAY={display}", f"--setenv=XAUTHORITY={auth}",
                     "--", "openbox", "--sm-disable")
        if result.returncode:
            raise RuntimeError(result.stdout)
    return display


def configure_service_display(headless):
    # A service-local override avoids changing the desktop for other user services.
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
    dropin = runtime / "systemd/user" / f"{SERVICE}.d/desktop.conf"
    dropin.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    if headless:
        lines.extend(("[Unit]", f"Requires={DISPLAY_SERVICE}", f"After={DISPLAY_SERVICE}"))
    lines.append("[Service]")
    names = ("DISPLAY", "XAUTHORITY", "WAYLAND_DISPLAY")
    absent = [name for name in names if name not in os.environ]
    if absent:
        lines.append("UnsetEnvironment=" + " ".join(absent))
    for name in names:
        if name in os.environ:
            value = os.environ[name].replace("%", "%%")
            lines.append("Environment=" + json.dumps(f"{name}={value}"))
    dropin.write_text("\n".join(lines) + "\n")
    gpu_dropin = dropin.with_name("headless-gpu.conf")
    if headless:
        # Hardware presentation on Xvfb can stall at terrain loading. Mesa's
        # software Vulkan renderer works without borrowing the user's display.
        icd = Path("/usr/share/vulkan/icd.d/lvp_icd.json")
        if not icd.is_file():
            raise RuntimeError("独立桌面需要 Mesa lavapipe Vulkan 驱动")
        gpu_dropin.write_text(
            '[Service]\n'
            'Environment="DXVK_FILTER_DEVICE_NAME=llvmpipe"\n'
            f'Environment="VK_ICD_FILENAMES={icd}"\n'
            'Environment="LP_NUM_THREADS=6"\n'
        )
    else:
        gpu_dropin.unlink(missing_ok=True)
    result = run("systemctl", "--user", "daemon-reload")
    if result.returncode:
        raise RuntimeError(result.stdout)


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
    parser.add_argument("--headless", action="store_true", help="在独立 :99 桌面运行，隔离输入和截图")
    args = parser.parse_args()
    if args.timeout < 10:
        parser.error("--timeout 至少为 10 秒")
    for command in ("systemctl", "journalctl", "xdotool", "tail"):
        if not shutil.which(command):
            parser.error(f"缺少命令：{command}")
    if not args.headless and not os.environ.get("DISPLAY"):
        parser.error("请在图形桌面的终端中运行（需要 DISPLAY）")
    if run("systemctl", "--user", "cat", SERVICE).returncode:
        parser.error(f"需要已有的用户服务：{SERVICE}")

    current = service_state()
    if args.headless:
        if current.get("ActiveState") in ("active", "activating") and not args.restart:
            parser.error("迁移正在运行的游戏到独立桌面请同时使用 --restart")
        headless_desktop()
        print("独立调试桌面已就绪：DISPLAY=:99")
    if args.mod:
        if current.get("ActiveState") in ("active", "activating") and not args.restart:
            parser.error("切换正在运行的 Mod 请同时使用 --restart")
        enable_mod(args.mod)
    else:
        load_path = USER_DIR / "dlc_load.json"
        if load_path.exists():
            print("沿用启用的 Mod：", json.loads(load_path.read_text()).get("enabled_mods", []))

    configure_service_display(args.headless)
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
