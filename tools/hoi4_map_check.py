#!/usr/bin/env python3
"""Module 4: HOI4 1.19.2 Map Topology Verifier, Semantic Exporter, and Read-Only Inspector.

Parses provinces.bmp, definition.csv, default.map, history/states/, map/strategicregions/,
map/railways.txt, map/adjacencies.csv, and map/supply_nodes.txt to assert pixel & graph
topology invariants, export world_topology.json, and generate map-inspector.html.
"""
from __future__ import annotations

import argparse
import base64
import collections
import csv
import io
import json
import os
import re
import sys
import time
from array import array
from pathlib import Path

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hoi4_parser import BareValueNode, BlockNode, parse_pdx_file, parse_loc_file

REPO = Path(__file__).resolve().parent.parent
DEFAULT_VANILLA = Path(os.environ.get("HOI4_VANILLA", "/mnt/windows_e/Hearts of Iron IV"))
TOPOLOGY_OUT = REPO / "docs" / "hoi4-modding" / "world_topology.json"
INSPECTOR_OUT = REPO / "assessment" / "map-inspector.html"


def resolve_map_file(mod_root: Path, vanilla: Path | None, rel: str) -> tuple[Path | None, str]:
    p = mod_root / rel
    if p.exists():
        return p, "mod"
    if vanilla:
        vp = vanilla / rel
        if vp.exists():
            return vp, "vanilla_fallback"
    return None, "missing"


def load_merged_dir(mod_root: Path, vanilla: Path | None, rel_dir: str) -> list[tuple[Path, str]]:
    """HOI4 merges history/states and map/strategicregions by overriding identical filenames."""
    by_name: dict[str, tuple[Path, str]] = {}
    descriptor = mod_root / "descriptor.mod"
    replaced = False
    if descriptor.is_file():
        text = descriptor.read_text(encoding="utf-8-sig")
        replacements = re.findall(r'replace_path\s*=\s*"([^"]+)"', text)
        replaced = any(rel_dir == item.rstrip("/") or rel_dir.startswith(item.rstrip("/") + "/") for item in replacements)
    if vanilla and not replaced and (vanilla / rel_dir).is_dir():
        for p in sorted((vanilla / rel_dir).glob("*.txt")):
            by_name[p.name] = (p, "vanilla")
    if (mod_root / rel_dir).is_dir():
        for p in sorted((mod_root / rel_dir).glob("*.txt")):
            by_name[p.name] = (p, "mod")
    return list(by_name.values())


def state_aliases(mod_root: Path, vanilla: Path | None) -> dict[str, set[str]]:
    """Read effective English/Chinese names, including replace localisation overlays."""
    names: dict[str, set[str]] = collections.defaultdict(set)
    for language in ("english", "simp_chinese"):
        files = {}
        for root in (vanilla, mod_root):
            if root and (root / "localisation" / language).is_dir():
                for path in sorted((root / "localisation" / language).rglob("*.yml")):
                    files[str(path.relative_to(root / "localisation" / language))] = path
        effective = {}
        for rel, path in sorted(files.items(), key=lambda item: ("replace/" in item[0], item[0])):
            _, entries, _ = parse_loc_file(str(path))
            effective.update({key: value for key, (_, value) in entries.items()})
        for key, value in effective.items():
            if key.startswith("STATE_") and not any(marker in value for marker in ("$", "[", "§")):
                names[key].add(value)
    return names


def parse_definition_csv(path: Path) -> tuple[dict[int, dict], dict[int, int]]:
    """Returns (provinces_by_id, rgb_int_to_pid) where rgb_int = (r<<16)|(g<<8)|b."""
    provs: dict[int, dict] = {}
    rgb_to_pid: dict[int, int] = {}
    with open(path, encoding="utf-8-sig", errors="replace", newline="") as fh:
        reader = csv.reader(fh, delimiter=";")
        for row in reader:
            if not row or len(row) < 8:
                continue
            try:
                pid = int(row[0].strip())
                r, g, b = int(row[1]), int(row[2]), int(row[3])
            except ValueError:
                continue
            ptype = row[4].strip().lower()
            coastal = row[5].strip().lower() == "true"
            terrain = row[6].strip()
            continent = int(row[7].strip()) if row[7].strip().isdigit() else 0
            rgb_int = (r << 16) | (g << 8) | b
            provs[pid] = {
                "id": pid,
                "rgb": [r, g, b],
                "rgb_int": rgb_int,
                "type": ptype,
                "coastal": coastal,
                "terrain": terrain,
                "continent": continent,
            }
            rgb_to_pid[rgb_int] = pid
    return provs, rgb_to_pid


def parse_states(state_files: list[tuple[Path, str]], mod_root: Path) -> tuple[dict[int, dict], dict[int, list[int]], list[dict]]:
    states: dict[int, dict] = {}
    prov_to_states: dict[int, list[int]] = collections.defaultdict(list)
    errors: list[dict] = []

    for path, origin in state_files:
        root, perrs = parse_pdx_file(str(path))
        if perrs:
            errors.append({"severity": "error", "code": "STATE_PARSE_ERROR", "file": str(path), "message": perrs[0].message})
        st_blk = root.get("state")
        if not isinstance(st_blk, BlockNode):
            continue
        id_n = st_blk.get("id")
        if not isinstance(id_n, BareValueNode) or not id_n.value.isdigit():
            continue
        sid = int(id_n.value)
        name_n = st_blk.get("name")
        sname = name_n.value if isinstance(name_n, BareValueNode) else f"STATE_{sid}"
        cat_n = st_blk.get("state_category")
        scat = cat_n.value if isinstance(cat_n, BareValueNode) else ""
        mp_n = st_blk.get("manpower")
        mp = int(mp_n.value) if isinstance(mp_n, BareValueNode) and mp_n.value.isdigit() else 0

        provs: list[int] = []
        p_blk = st_blk.get("provinces")
        if isinstance(p_blk, BlockNode):
            for bv in p_blk.bare_values():
                if bv.value.isdigit():
                    pid = int(bv.value)
                    provs.append(pid)
                    prov_to_states[pid].append(sid)

        owner = ""
        cores: list[str] = []
        vps: dict[int, int] = {}
        hist = st_blk.get("history")
        if isinstance(hist, BlockNode):
            on = hist.get("owner")
            if isinstance(on, BareValueNode):
                owner = on.value
            for ca in hist.get_all("add_core_of"):
                if isinstance(ca.value, BareValueNode):
                    cores.append(ca.value.value)
            for vpa in hist.get_all("victory_points"):
                if isinstance(vpa.value, BlockNode):
                    vals = [int(b.value) for b in vpa.value.bare_values() if b.value.isdigit()]
                    if len(vals) >= 2:
                        vps[vals[0]] = vals[1]

        try:
            rel_file = str(path.relative_to(mod_root))
        except ValueError:
            rel_file = f"vanilla:{path.name}"

        prov_set = set(provs)
        for vp_pid, pts in vps.items():
            if vp_pid not in prov_set:
                errors.append({
                    "severity": "error",
                    "code": "VP_OUTSIDE_STATE",
                    "state_id": sid,
                    "province_id": vp_pid,
                    "file": rel_file,
                    "message": f"State {sid} ({sname}) has victory_points on province {vp_pid} which is not in its provinces list",
                })

        states[sid] = {
            "id": sid,
            "name": sname,
            "owner": owner,
            "cores": cores,
            "manpower": mp,
            "state_category": scat,
            "provinces": provs,
            "victory_points": vps,
            "vp_total": sum(vps.values()),
            "origin": origin,
            "file": rel_file,
        }
    return states, prov_to_states, errors


def parse_strategic_regions(sr_files: list[tuple[Path, str]], mod_root: Path) -> tuple[dict[int, dict], dict[int, list[int]]]:
    regions: dict[int, dict] = {}
    prov_to_srs: dict[int, list[int]] = collections.defaultdict(list)
    for path, origin in sr_files:
        root, _ = parse_pdx_file(str(path))
        sr_blk = root.get("strategic_region")
        if not isinstance(sr_blk, BlockNode):
            continue
        id_n = sr_blk.get("id")
        if not isinstance(id_n, BareValueNode) or not id_n.value.isdigit():
            continue
        srid = int(id_n.value)
        name_n = sr_blk.get("name")
        srname = name_n.value if isinstance(name_n, BareValueNode) else f"STRATEGICREGION_{srid}"
        provs: list[int] = []
        pb = sr_blk.get("provinces")
        if isinstance(pb, BlockNode):
            for bv in pb.bare_values():
                if bv.value.isdigit():
                    pid = int(bv.value)
                    provs.append(pid)
                    prov_to_srs[pid].append(srid)
        try:
            rel_file = str(path.relative_to(mod_root))
        except ValueError:
            rel_file = f"vanilla:{path.name}"
        regions[srid] = {"id": srid, "name": srname, "provinces": provs, "origin": origin, "file": rel_file}
    return regions, prov_to_srs


def parse_railways(path: Path) -> list[tuple[int, int, list[int]]]:
    """Parse railways.txt lines: `<level> <count> <p1> <p2> ...`."""
    lines_out: list[tuple[int, int, list[int]]] = []
    txt = path.read_bytes().decode("utf-8-sig", errors="replace")
    for idx, line in enumerate(txt.splitlines(), start=1):
        s = line.split("#", 1)[0].strip()
        if not s:
            continue
        nums = [int(x) for x in s.split() if x.isdigit()]
        if len(nums) >= 4:
            level, count = nums[0], nums[1]
            provs = nums[2 : 2 + count]
            lines_out.append((idx, level, provs))
    return lines_out


def parse_adjacencies(path: Path) -> list[dict]:
    adj: list[dict] = []
    with open(path, encoding="utf-8-sig", errors="replace", newline="") as fh:
        reader = csv.reader(fh, delimiter=";")
        for lineno, row in enumerate(reader, start=1):
            if not row or lineno == 1 or row[0].startswith("#"):
                continue
            if len(row) < 4:
                continue
            try:
                p_from = int(row[0].strip())
                p_to = int(row[1].strip())
            except ValueError:
                continue
            if p_from < 0 or p_to < 0:
                continue
            adj.append({
                "line": lineno,
                "from": p_from,
                "to": p_to,
                "type": row[2].strip(),
                "through": int(row[3].strip()) if row[3].strip().lstrip("-").isdigit() else -1,
            })
    return adj


def effective_province_adjacency(pixel_adj, rows):
    """Potential connections, including straits, with impassable edges removed.

    Canal/strait access rules remain runtime conditions, not static reachability.
    Impassable takes precedence even if a pair also has a sea row.
    """
    graph = {pid: set(neighbors) for pid, neighbors in pixel_adj.items()}
    for row in rows:
        if row["type"].lower() == "sea":
            u, v = row["from"], row["to"]
            graph.setdefault(u, set()).add(v)
            graph.setdefault(v, set()).add(u)
    for row in rows:
        if row["type"].lower() == "impassable":
            u, v = row["from"], row["to"]
            graph.get(u, set()).discard(v)
            graph.get(v, set()).discard(u)
    return graph


def analyze_provinces_bmp(bmp_path: Path, rgb_to_pid: dict[int, int], provs: dict[int, dict]):
    """High-speed pixel & adjacency scan on provinces.bmp."""
    img = Image.open(bmp_path).convert("RGB")
    w, h = img.size
    raw = img.tobytes()

    # Build dense pid grid (array('i')) using cached RGB->pid lookup
    pid_grid = array("i", [-1]) * (w * h)
    unknown_rgb: dict[int, tuple[int, int, int]] = {}  # rgb_int -> (first_x, first_y, count)
    pid_pixel_count: collections.Counter = collections.Counter()
    pid_sum_x: collections.Counter = collections.Counter()
    pid_sum_y: collections.Counter = collections.Counter()
    pid_sample_xy: dict[int, tuple[int, int]] = {}

    local_rgb_map = rgb_to_pid
    # Iterate flat bytes in chunks of 3 per row for speed
    idx = 0
    for y in range(h):
        row_off = y * w
        for x in range(w):
            rgb = (raw[idx] << 16) | (raw[idx + 1] << 8) | raw[idx + 2]
            idx += 3
            pid = local_rgb_map.get(rgb)
            if pid is None:
                if rgb in unknown_rgb:
                    ux, uy, cnt = unknown_rgb[rgb]
                    unknown_rgb[rgb] = (ux, uy, cnt + 1)
                else:
                    unknown_rgb[rgb] = (x, y, 1)
                pid_grid[row_off + x] = -1
            else:
                pid_grid[row_off + x] = pid
                pid_pixel_count[pid] += 1
                pid_sum_x[pid] += x
                pid_sum_y[pid] += y
                if pid not in pid_sample_xy:
                    pid_sample_xy[pid] = (x, y)

    # Adjacency + X-crossing scan
    adj_pairs: set[tuple[int, int]] = set()
    x_crossings: list[dict] = []

    for y in range(h - 1):
        r0 = y * w
        r1 = (y + 1) * w
        for x in range(w - 1):
            a = pid_grid[r0 + x]
            b = pid_grid[r0 + x + 1]
            c = pid_grid[r1 + x]
            d = pid_grid[r1 + x + 1]
            if a != b and a >= 0 and b >= 0:
                adj_pairs.add((a, b) if a < b else (b, a))
            if a != c and a >= 0 and c >= 0:
                adj_pairs.add((a, c) if a < c else (c, a))
            if a != b and a != c and a != d and b != c and b != d and c != d:
                if a >= 0 and b >= 0 and c >= 0 and d >= 0:
                    x_crossings.append({
                        "x": x,
                        "y": y,
                        "provinces": [a, b, c, d],
                    })
    # Last column vertical & last row horizontal
    for y in range(h - 1):
        a = pid_grid[y * w + (w - 1)]
        c = pid_grid[(y + 1) * w + (w - 1)]
        if a != c and a >= 0 and c >= 0:
            adj_pairs.add((a, c) if a < c else (c, a))
    r_last = (h - 1) * w
    for x in range(w - 1):
        a = pid_grid[r_last + x]
        b = pid_grid[r_last + x + 1]
        if a != b and a >= 0 and b >= 0:
            adj_pairs.add((a, b) if a < b else (b, a))

    # Build adjacency dict
    adj: dict[int, set[int]] = collections.defaultdict(set)
    for u, v in adj_pairs:
        adj[u].add(v)
        adj[v].add(u)

    # Single-pixel provinces
    single_pixels = [
        {"province_id": pid, "x": pid_sample_xy[pid][0], "y": pid_sample_xy[pid][1]}
        for pid, cnt in pid_pixel_count.items()
        if cnt == 1
    ]

    # Coastal consistency (land touching sea/ocean)
    coastal_mismatches: list[dict] = []
    for pid, pinfo in provs.items():
        if pinfo["type"] != "land" or pid not in pid_pixel_count:
            continue
        touches_sea = any(provs.get(nbr, {}).get("type") == "sea" for nbr in adj.get(pid, ()))
        if touches_sea != pinfo["coastal"]:
            sx, sy = pid_sample_xy.get(pid, (0, 0))
            coastal_mismatches.append({
                "province_id": pid,
                "defined_coastal": pinfo["coastal"],
                "actual_touches_sea": touches_sea,
                "x": sx,
                "y": sy,
            })

    centroids = {
        pid: (round(pid_sum_x[pid] / cnt, 1), round(pid_sum_y[pid] / cnt, 1))
        for pid, cnt in pid_pixel_count.items()
        if cnt > 0
    }

    return {
        "width": w,
        "height": h,
        "pid_grid": pid_grid,
        "unknown_rgb": unknown_rgb,
        "pixel_counts": pid_pixel_count,
        "sample_xy": pid_sample_xy,
        "centroids": centroids,
        "adj": adj,
        "single_pixels": single_pixels,
        "x_crossings": x_crossings,
        "coastal_mismatches": coastal_mismatches,
    }


def generate_inspector_html(
    out_path: Path,
    bmp_info: dict,
    provs: dict[int, dict],
    states: dict[int, dict],
    prov_to_states: dict[int, list[int]],
    regions: dict[int, dict],
    prov_to_srs: dict[int, list[int]],
    errors: list[dict],
) -> None:
    """Create self-contained HTML5 Canvas Map Inspector with downsampled 2816x1024 ID-encoded PNG."""
    w, h = bmp_info["width"], bmp_info["height"]
    scale = 2
    dw, dh = w // scale, h // scale
    grid = bmp_info["pid_grid"]

    # Encode pid as 24-bit RGB (pid=0 -> 0,0,0; pid<0 unknown -> 255,0,255)
    id_bytes = bytearray(dw * dh * 3)
    out_i = 0
    for y in range(0, h, scale):
        row = y * w
        for x in range(0, w, scale):
            pid = grid[row + x]
            if pid < 0:
                id_bytes[out_i] = 255
                id_bytes[out_i + 1] = 255
                id_bytes[out_i + 2] = 255
            else:
                id_bytes[out_i] = (pid >> 16) & 255
                id_bytes[out_i + 1] = (pid >> 8) & 255
                id_bytes[out_i + 2] = pid & 255
            out_i += 3

    png_img = Image.frombytes("RGB", (dw, dh), bytes(id_bytes))
    buf = io.BytesIO()
    png_img.save(buf, format="PNG", optimize=True)
    png_b64 = base64.b64encode(buf.getvalue()).decode("ascii")

    # Compact province metadata for Canvas coloring & tooltip
    prov_meta = {}
    for pid, pinfo in provs.items():
        if pid not in bmp_info["pixel_counts"]:
            continue
        sids = prov_to_states.get(pid, [])
        srids = prov_to_srs.get(pid, [])
        sid = sids[0] if sids else 0
        srid = srids[0] if srids else 0
        owner = states[sid]["owner"] if sid in states else ""
        prov_meta[str(pid)] = [
            pinfo["type"][0],  # 'l', 's', 'o' (lake)
            1 if pinfo["coastal"] else 0,
            sid,
            owner,
            srid,
            pinfo["rgb"],
            sorted(list(bmp_info["adj"].get(pid, ())))[:16],
            states[sid]["file"] if sid in states else "",
        ]

    payload = {
        "fullW": w,
        "fullH": h,
        "dw": dw,
        "dh": dh,
        "scale": scale,
        "provs": prov_meta,
        "errors": errors[:500],
    }
    payload_json = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>HOI4 1.19.2 Map Topology Inspector — 1947-Victory-Day</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: ui-sans-serif, system-ui, sans-serif; background: #0f172a; color: #e2e8f0; display: flex; height: 100vh; overflow: hidden; }}
  #sidebar {{ width: 340px; background: #1e293b; border-right: 1px solid #334155; display: flex; flex-direction: column; padding: 12px; gap: 10px; overflow-y: auto; }}
  #main {{ flex: 1; position: relative; overflow: hidden; background: #020617; cursor: crosshair; }}
  canvas {{ image-rendering: pixelated; transform-origin: 0 0; }}
  h1 {{ font-size: 15px; margin: 0; color: #f8fafc; }}
  .row {{ display: flex; gap: 6px; flex-wrap: wrap; }}
  button {{ background: #334155; color: #f1f5f9; border: 1px solid #475569; padding: 5px 10px; border-radius: 6px; cursor: pointer; font-size: 12px; }}
  button.active {{ background: #2563eb; border-color: #60a5fa; }}
  .card {{ background: #0f172a; border: 1px solid #334155; border-radius: 8px; padding: 10px; font-size: 12px; line-height: 1.5; }}
  .err-item {{ padding: 6px 8px; border-bottom: 1px solid #1e293b; cursor: pointer; font-size: 11px; }}
  .err-item:hover {{ background: #1e293b; }}
  .badge {{ display: inline-block; padding: 1px 6px; border-radius: 4px; font-size: 10px; font-weight: 600; background: #991b1b; color: #fecaca; margin-right: 4px; }}
  .badge.warn {{ background: #92400e; color: #fde68a; }}
  #err-list {{ max-height: 280px; overflow-y: auto; border: 1px solid #334155; border-radius: 6px; background: #0f172a; }}
  .mono {{ font-family: ui-monospace, monospace; font-size: 11px; color: #93c5fd; }}
</style>
</head>
<body>
<div id="sidebar">
  <h1>HOI4 地图拓扑只读检查器</h1>
  <div class="row" id="layers">
    <button data-layer="owner" class="active">Owner 国家</button>
    <button data-layer="state">State 州</button>
    <button data-layer="sr">Strategic Region</button>
    <button data-layer="coastal">Coastal 海岸</button>
    <button data-layer="error">仅看错误</button>
  </div>
  <div class="row">
    <button id="btn-reset">重置缩放</button>
    <span class="mono" id="zoom-lbl">100%</span>
  </div>
  <div class="card" id="inspector">点击地图任意像素查看 Province / State / 邻接 / 源文件路径。滚轮缩放，按住左键拖拽。</div>
  <div>
    <div style="font-size:12px;font-weight:600;margin-bottom:4px;">拓扑断言问题 (<span id="err-cnt">0</span>)</div>
    <div id="err-list"></div>
  </div>
</div>
<div id="main">
  <canvas id="cv"></canvas>
</div>
<script>
const DATA = {payload_json};
const PNG_B64 = "{png_b64}";

function hashColor(str) {{
  let h = 2166136261;
  for (let i = 0; i < str.length; i++) {{
    h ^= str.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }}
  return [45 + ((h >>> 0) % 180), 45 + ((h >>> 8) % 180), 45 + ((h >>> 16) % 180)];
}}

const cv = document.getElementById('cv');
const ctx = cv.getContext('2d');
const main = document.getElementById('main');
cv.width = DATA.dw;
cv.height = DATA.dh;

let idPixels = null;
let baseImgData = null;
let layer = 'owner';
let zoom = 0.45, panX = 10, panY = 10;
let drag = false, moved = false, lx = 0, ly = 0;
let blinkOn = true;

function applyTransform() {{
  cv.style.transform = `translate(${{panX}}px, ${{panY}}px) scale(${{zoom}})`;
  document.getElementById('zoom-lbl').textContent = Math.round(zoom * 100) + '%';
}}

function renderLayer() {{
  if (!idPixels) return;
  const img = ctx.createImageData(DATA.dw, DATA.dh);
  const d = img.data;
  const colorCache = {{}};
  for (let i = 0; i < idPixels.length; i += 4) {{
    const pid = (idPixels[i] << 16) | (idPixels[i+1] << 8) | idPixels[i+2];
    if (pid === 0xFFFFFF) {{
      d[i] = 255; d[i+1] = 0; d[i+2] = 255; d[i+3] = 255;
      continue;
    }}
    const info = DATA.provs[pid];
    if (!info) {{
      d[i] = 15; d[i+1] = 23; d[i+2] = 42; d[i+3] = 255;
      continue;
    }}
    const ptype = info[0], coastal = info[1], sid = info[2], owner = info[3], srid = info[4];
    let rgb;
    if (ptype !== 'l') {{
      rgb = ptype === 's' ? [18, 38, 68] : [28, 65, 98];
    }} else if (layer === 'owner') {{
      const k = 'O:' + (owner || '_NONE');
      rgb = colorCache[k] || (colorCache[k] = owner ? hashColor(k) : [180, 40, 40]);
    }} else if (layer === 'state') {{
      const k = 'S:' + sid;
      rgb = colorCache[k] || (colorCache[k] = sid ? hashColor(k) : [180, 40, 40]);
    }} else if (layer === 'sr') {{
      const k = 'R:' + srid;
      rgb = colorCache[k] || (colorCache[k] = srid ? hashColor(k) : [180, 40, 40]);
    }} else if (layer === 'coastal') {{
      rgb = coastal ? [34, 197, 94] : [100, 116, 139];
    }} else {{
      rgb = [51, 65, 85];
    }}
    d[i] = rgb[0]; d[i+1] = rgb[1]; d[i+2] = rgb[2]; d[i+3] = 255;
  }}
  baseImgData = img;
  drawFrame();
}}

function drawFrame() {{
  if (!baseImgData) return;
  ctx.putImageData(baseImgData, 0, 0);
  if (blinkOn) {{
    ctx.strokeStyle = '#ff2e63';
    ctx.lineWidth = 2;
    for (const e of DATA.errors) {{
      if (e.x !== undefined && e.y !== undefined) {{
        const ex = e.x / DATA.scale, ey = e.y / DATA.scale;
        ctx.beginPath();
        ctx.arc(ex, ey, 6, 0, Math.PI * 2);
        ctx.stroke();
      }}
    }}
  }}
}}

setInterval(() => {{ blinkOn = !blinkOn; drawFrame(); }}, 600);

const im = new Image();
im.onload = () => {{
  const off = document.createElement('canvas');
  off.width = DATA.dw; off.height = DATA.dh;
  const octx = off.getContext('2d');
  octx.drawImage(im, 0, 0);
  idPixels = octx.getImageData(0, 0, DATA.dw, DATA.dh).data;
  renderLayer();
  applyTransform();
}};
im.src = 'data:image/png;base64,' + PNG_B64;

document.getElementById('layers').addEventListener('click', (ev) => {{
  if (ev.target.tagName !== 'BUTTON') return;
  document.querySelectorAll('#layers button').forEach(b => b.classList.remove('active'));
  ev.target.classList.add('active');
  layer = ev.target.dataset.layer;
  renderLayer();
}});

document.getElementById('btn-reset').addEventListener('click', () => {{
  zoom = 0.45; panX = 10; panY = 10; applyTransform();
}});

main.addEventListener('wheel', (e) => {{
  e.preventDefault();
  const rect = main.getBoundingClientRect();
  const mx = e.clientX - rect.left, my = e.clientY - rect.top;
  const factor = e.deltaY < 0 ? 1.2 : 1 / 1.2;
  const nz = Math.max(0.2, Math.min(16, zoom * factor));
  panX = mx - (mx - panX) * (nz / zoom);
  panY = my - (my - panY) * (nz / zoom);
  zoom = nz;
  applyTransform();
}}, {{ passive: false }});

main.addEventListener('mousedown', (e) => {{ drag = true; moved = false; lx = e.clientX; ly = e.clientY; }});
window.addEventListener('mouseup', () => {{ drag = false; }});
window.addEventListener('mousemove', (e) => {{
  if (!drag) return;
  if (Math.abs(e.clientX - lx) > 3 || Math.abs(e.clientY - ly) > 3) moved = true;
  panX += e.clientX - lx; panY += e.clientY - ly;
  lx = e.clientX; ly = e.clientY;
  applyTransform();
}});

cv.addEventListener('click', (e) => {{
  if (moved || !idPixels) return;
  const rect = cv.getBoundingClientRect();
  const dx = Math.floor((e.clientX - rect.left) / zoom);
  const dy = Math.floor((e.clientY - rect.top) / zoom);
  if (dx < 0 || dy < 0 || dx >= DATA.dw || dy >= DATA.dh) return;
  const idx = (dy * DATA.dw + dx) * 4;
  const pid = (idPixels[idx] << 16) | (idPixels[idx+1] << 8) | idPixels[idx+2];
  const fx = dx * DATA.scale, fy = dy * DATA.scale;
  const info = DATA.provs[pid];
  const box = document.getElementById('inspector');
  if (pid === 0xFFFFFF || !info) {{
    box.innerHTML = `<b>未注册像素</b><br>坐标: (${{fx}}, ${{fy}})`;
    return;
  }}
  box.innerHTML = `
    <div><b>Province #${{pid}}</b> (${{fx}}, ${{fy}})</div>
    <div>RGB: <span class="mono">${{info[5].join(',')}}</span> | 类型: ${{info[0]}} | Coastal: ${{info[1] ? 'true' : 'false'}}</div>
    <div>State ID: <b>${{info[2] || '未分配'}}</b> | Owner: <b>${{info[3] || '-'}}</b> | SR: ${{info[4] || '-'}}</div>
    <div>邻接 Province: <span class="mono">${{info[6].join(', ')}}</span></div>
    <div>源文件: <span class="mono">${{info[7] || '-'}}</span></div>
  `;
}});

const errList = document.getElementById('err-list');
document.getElementById('err-cnt').textContent = DATA.errors.length;
for (const e of DATA.errors) {{
  const div = document.createElement('div');
  div.className = 'err-item';
  const isWarn = e.severity === 'warning';
  div.innerHTML = `<span class="badge ${{isWarn ? 'warn' : ''}}">${{e.code}}</span>${{e.message}}`;
  if (e.x !== undefined && e.y !== undefined) {{
    div.addEventListener('click', () => {{
      zoom = 4;
      const rect = main.getBoundingClientRect();
      panX = rect.width / 2 - (e.x / DATA.scale) * zoom;
      panY = rect.height / 2 - (e.y / DATA.scale) * zoom;
      applyTransform();
    }});
  }}
  errList.appendChild(div);
}}
</script>
</body>
</html>"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")


def check_required_building_sites(path, bmp_path, rgb_to_pid, states, prov_to_states):
    """The engine aborts campaign creation when these state spawn points are absent."""
    issues = []
    sites = collections.defaultdict(set)
    with Image.open(bmp_path) as image:
        for lineno, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
            fields = line.split("#", 1)[0].strip().split(";")
            if len(fields) < 7 or fields[1] not in {"air_base", "rocket_site_spawn"}:
                continue
            sid, kind = int(fields[0]), fields[1]
            sites[kind].add(sid)
            x, y = int(float(fields[2])), image.height - 1 - int(float(fields[4]))
            pid = None
            if 0 <= x < image.width and 0 <= y < image.height:
                r, g, b = image.getpixel((x, y))
                pid = rgb_to_pid.get((r << 16) | (g << 8) | b)
            if sid not in prov_to_states.get(pid, []):
                issues.append({
                    "code": "INVALID_BUILDING_SITE",
                    "severity": "error",
                    "state_id": sid,
                    "message": f"buildings.txt line {lineno}: {kind} for state {sid} lies in province {pid} outside that state",
                })
    for kind in ("air_base", "rocket_site_spawn"):
        for sid in sorted(set(states) - sites[kind]):
            issues.append({
                "code": "MISSING_BUILDING_SITE",
                "severity": "error",
                "state_id": sid,
                "message": f"State {sid} has no {kind} spawn point in buildings.txt",
            })
    return issues


def run_map_check(mod_root: Path, vanilla: Path | None, write_inspector: bool = True, write_topology: bool = True) -> dict:
    t0 = time.time()
    bmp_path, bmp_src = resolve_map_file(mod_root, vanilla, "map/provinces.bmp")
    def_path, def_src = resolve_map_file(mod_root, vanilla, "map/definition.csv")
    if not bmp_path or not def_path:
        raise SystemExit("Missing provinces.bmp or definition.csv")

    provs, rgb_to_pid = parse_definition_csv(def_path)
    bmp_info = analyze_provinces_bmp(bmp_path, rgb_to_pid, provs)

    state_files = load_merged_dir(mod_root, vanilla, "history/states")
    states, prov_to_states, state_errs = parse_states(state_files, mod_root)

    sr_files = load_merged_dir(mod_root, vanilla, "map/strategicregions")
    regions, prov_to_srs = parse_strategic_regions(sr_files, mod_root)

    issues: list[dict] = list(state_errs)
    buildings_path, _ = resolve_map_file(mod_root, vanilla, "map/buildings.txt")
    if buildings_path:
        issues.extend(check_required_building_sites(buildings_path, bmp_path, rgb_to_pid, states, prov_to_states))

    for rgb, (ux, uy, cnt) in sorted(bmp_info["unknown_rgb"].items(), key=lambda x: -x[1][2]):
        r, g, b = (rgb >> 16) & 255, (rgb >> 8) & 255, rgb & 255
        issues.append({
            "code": "UNREGISTERED_RGB",
            "severity": "error",
            "x": ux,
            "y": uy,
            "count": cnt,
            "message": f"Unregistered RGB ({r},{g},{b}) at ({ux},{uy}) x{cnt} px — not in definition.csv",
        })

    for sp in bmp_info["single_pixels"]:
        issues.append({
            "code": "SINGLE_PIXEL_PROVINCE",
            "severity": "warning",
            "x": sp["x"],
            "y": sp["y"],
            "province_id": sp["province_id"],
            "message": f"Single-pixel province {sp['province_id']} at ({sp['x']},{sp['y']})",
        })

    for xc in bmp_info["x_crossings"]:
        issues.append({
            "code": "X_CROSSING",
            "severity": "warning",
            "x": xc["x"],
            "y": xc["y"],
            "provinces": xc["provinces"],
            "message": f"4-province X-crossing {xc['provinces']} at ({xc['x']},{xc['y']})",
        })

    for cm in bmp_info["coastal_mismatches"]:
        issues.append({
            "code": "COASTAL_MISMATCH",
            "severity": "error",
            "x": cm["x"],
            "y": cm["y"],
            "province_id": cm["province_id"],
            "message": f"Province {cm['province_id']} coastal={cm['defined_coastal']} in definition.csv but touches_sea={cm['actual_touches_sea']} at ({cm['x']},{cm['y']})",
        })

    # State coverage & overlap on land provinces appearing in BMP
    for pid, cnt in bmp_info["pixel_counts"].items():
        if pid == 0:
            continue
        pinfo = provs.get(pid)
        if not pinfo:
            continue
        if pinfo["type"] == "land":
            sids = prov_to_states.get(pid, [])
            if len(sids) == 0:
                sx, sy = bmp_info["sample_xy"][pid]
                issues.append({
                    "code": "UNASSIGNED_LAND_PROVINCE",
                    "severity": "error",
                    "x": sx,
                    "y": sy,
                    "province_id": pid,
                    "message": f"Land province {pid} at ({sx},{sy}) is not assigned to any state",
                })
            elif len(sids) > 1:
                sx, sy = bmp_info["sample_xy"][pid]
                issues.append({
                    "code": "DUPLICATE_STATE_PROVINCE",
                    "severity": "error",
                    "x": sx,
                    "y": sy,
                    "province_id": pid,
                    "states": sids,
                    "message": f"Province {pid} assigned to multiple states: {sids}",
                })

        # Strategic region check
        srids = prov_to_srs.get(pid, [])
        if pinfo["type"] in ("land", "sea") and len(srids) == 0:
            sx, sy = bmp_info["sample_xy"][pid]
            issues.append({
                "code": "UNASSIGNED_STRATEGIC_REGION",
                "severity": "warning",
                "x": sx,
                "y": sy,
                "province_id": pid,
                "message": f"Province {pid} ({pinfo['type']}) has no strategic_region",
            })
        elif len(srids) > 1:
            sx, sy = bmp_info["sample_xy"][pid]
            issues.append({
                "code": "DUPLICATE_STRATEGIC_REGION",
                "severity": "error",
                "x": sx,
                "y": sy,
                "province_id": pid,
                "message": f"Province {pid} in multiple strategic_regions: {srids}",
            })

    # Adjacencies check
    adj_path, adj_src = resolve_map_file(mod_root, vanilla, "map/adjacencies.csv")
    valid_adjacencies = []
    if adj_path:
        for row in parse_adjacencies(adj_path):
            pf, pt = row["from"], row["to"]
            if pf not in provs or pt not in provs:
                issues.append({
                    "code": "INVALID_ADJACENCY_PROVINCE",
                    "severity": "error",
                    "message": f"adjacencies.csv line {row['line']}: unknown province ({pf} -> {pt})",
                })
            else:
                valid_adjacencies.append(row)
    effective_adj = effective_province_adjacency(bmp_info["adj"], valid_adjacencies)

    # Railways continuity check
    rail_path, rail_src = resolve_map_file(mod_root, vanilla, "map/railways.txt")
    if rail_path:
        for lineno, level, rprovs in parse_railways(rail_path):
            for u, v in zip(rprovs, rprovs[1:]):
                if v not in effective_adj.get(u, ()):
                    ux, uy = bmp_info["sample_xy"].get(u, (0, 0))
                    issues.append({
                        "code": "DISCONNECTED_RAILWAY",
                        "severity": "error",
                        "x": ux,
                        "y": uy,
                        "message": f"railways.txt line {lineno} (lvl {level}): province {u} -> {v} are not adjacent",
                    })

    # Build world_topology.json
    if write_topology:
        state_adj: dict[int, set[int]] = collections.defaultdict(set)
        for pid, nbrs in effective_adj.items():
            s_u = prov_to_states.get(pid, [])
            if not s_u:
                continue
            su = s_u[0]
            for nb in nbrs:
                s_v = prov_to_states.get(nb, [])
                if s_v and s_v[0] != su:
                    state_adj[su].add(s_v[0])
                    state_adj[s_v[0]].add(su)

        aliases = state_aliases(mod_root, vanilla)
        topo_states = {}
        for sid, st in sorted(states.items()):
            st_provs = st["provinces"]
            is_coastal = any(provs.get(p, {}).get("coastal", False) for p in st_provs)
            sr_set = sorted({sr for p in st_provs for sr in prov_to_srs.get(p, [])})
            pts = [bmp_info["centroids"][p] for p in st_provs if p in bmp_info["centroids"]]
            cx = round(sum(x for x, _ in pts) / len(pts), 1) if pts else 0.0
            cy = round(sum(y for _, y in pts) / len(pts), 1) if pts else 0.0
            topo_states[str(sid)] = {
                "id": sid,
                "name": st["name"],
                "aliases": sorted(aliases.get(st["name"], set()) | {
                    re.sub(r"^\d+\s*-\s*", "", Path(st["file"].removeprefix("vanilla:")).stem)
                }),
                "owner": st["owner"],
                "cores": st["cores"],
                "manpower": st["manpower"],
                "state_category": st["state_category"],
                "coastal": is_coastal,
                "vp_total": st["vp_total"],
                "victory_points": st["victory_points"],
                "provinces_count": len(st_provs),
                "adjacent_states": sorted(state_adj.get(sid, set())),
                "strategic_regions": sr_set,
                "center_xy": [cx, cy],
                "origin": st["origin"],
                "file": st["file"],
            }

        TOPOLOGY_OUT.parent.mkdir(parents=True, exist_ok=True)
        TOPOLOGY_OUT.write_text(
            json.dumps(
                {
                    "dimensions": [bmp_info["width"], bmp_info["height"]],
                    "state_count": len(topo_states),
                    "province_count": len(bmp_info["pixel_counts"]),
                    "states": topo_states,
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    if write_inspector:
        generate_inspector_html(
            INSPECTOR_OUT,
            bmp_info,
            provs,
            states,
            prov_to_states,
            regions,
            prov_to_srs,
            issues,
        )

    elapsed = round(time.time() - t0, 2)
    by_code = collections.Counter(i["code"] for i in issues)
    return {
        "elapsed_s": elapsed,
        "bmp_size": [bmp_info["width"], bmp_info["height"]],
        "sources": {"provinces_bmp": bmp_src, "definition_csv": def_src, "railways_txt": rail_src, "adjacencies_csv": adj_src},
        "states": len(states),
        "strategic_regions": len(regions),
        "provinces_in_bmp": len(bmp_info["pixel_counts"]),
        "issue_counts": dict(by_code),
        "issues": issues,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="HOI4 1.19.2 Map Topology Verifier & Inspector Generator")
    ap.add_argument("--mod-root", default=str(REPO))
    ap.add_argument("--vanilla", default=str(DEFAULT_VANILLA))
    ap.add_argument("--no-inspector", action="store_true")
    ap.add_argument("--no-topology", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true", help="Return 1 when any error is found")
    args = ap.parse_args()

    res = run_map_check(
        Path(args.mod_root),
        Path(args.vanilla) if args.vanilla else None,
        write_inspector=not args.no_inspector,
        write_topology=not args.no_topology,
    )
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"HOI4 Map Topology Check ({res['elapsed_s']}s) — BMP {res['bmp_size'][0]}x{res['bmp_size'][1]}")
        print(f"  States: {res['states']} | Strategic Regions: {res['strategic_regions']} | Provinces in BMP: {res['provinces_in_bmp']}")
        print(f"  Issue summary: {res['issue_counts'] or 'NONE'}")
        for iss in res["issues"][:25]:
            print(f"  [{iss['code']}] {iss['message']}")
        if not args.no_topology:
            print(f"  Exported: {TOPOLOGY_OUT.relative_to(REPO)}")
        if not args.no_inspector:
            print(f"  Generated Inspector UI: {INSPECTOR_OUT.relative_to(REPO)}")
    return int(args.strict and any(i["severity"] == "error" for i in res["issues"]))


if __name__ == "__main__":
    sys.exit(main())
