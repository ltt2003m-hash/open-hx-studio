"""车间制造工艺包引擎：6m 定尺 1D 最优下料排料、TIG/SAW 焊接工艺卡 (WPS)、CNC 钻孔 G-Code (.nc)、试压保压记录表及现场卡尺公差检具卡。"""

from __future__ import annotations

import csv
import io
import math
import re
from typing import Any, Dict, List, Optional, Tuple

from .materials import get_material_spec, list_materials, resolve_material_key

_MAT_DENSITY: Dict[str, float] = {
    m["key"]: float(m["density_kg_m3"]) for m in list_materials(strict_5alloy_mode=False)
}


def _norm_zero(v: float, tol: float = 1e-12) -> float:
    return 0.0 if abs(v) < tol else v + 0.0


def _finite_float(val: Any, name: str, min_val: Optional[float] = None, allow_zero: bool = True) -> float:
    if isinstance(val, bool) or val is None:
        raise ValueError(f"{name} must be a finite number.")
    f = float(val)
    if not math.isfinite(f):
        raise ValueError(f"{name} must be finite (got {val!r}).")
    if min_val is not None:
        if allow_zero and f < min_val:
            raise ValueError(f"{name} must be >= {min_val} (got {f}).")
        if not allow_zero and f <= min_val:
            raise ValueError(f"{name} must be > {min_val} (got {f}).")
    return _norm_zero(f)


def _pos_int(val: Any, name: str, min_val: int = 1) -> int:
    if isinstance(val, bool) or val is None:
        raise ValueError(f"{name} must be an integer >= {min_val}.")
    f = float(val)
    if not math.isfinite(f) or int(f) != f or int(f) < min_val:
        raise ValueError(f"{name} must be an integer >= {min_val} (got {val!r}).")
    return int(f)


def _canon_material(mat: Any, name: str = "material", *, strict_5alloy_mode: bool = False) -> str:
    return resolve_material_key(mat, strict_5alloy_mode=strict_5alloy_mode, field_name=name)


def optimize_cutting_stock_1d(
    demands: List[Dict[str, Any]],
    stock_length_mm: float = 6000.0,
    kerf_mm: float = 4.0,
    min_reusable_offcut_mm: float = 300.0,
) -> Dict[str, Any]:
    """6m 定尺 1D 混合长度最优化下料排料求解器（BFD + 小规模精确分支定界 B&B）。"""
    if not isinstance(demands, list) or len(demands) == 0:
        raise ValueError("demands must be a non-empty list of {part_id, length_mm, qty}.")
    stock_len = _finite_float(stock_length_mm, "stock_length_mm", 0.0, allow_zero=False)
    kerf = _finite_float(kerf_mm, "kerf_mm", 0.0, allow_zero=True)
    min_reusable = _finite_float(min_reusable_offcut_mm, "min_reusable_offcut_mm", 0.0, allow_zero=True)

    pieces: List[Tuple[float, str]] = []
    splice_parts: List[Dict[str, Any]] = []
    warnings: List[str] = []

    for item in demands:
        if not isinstance(item, dict):
            raise ValueError("Each demand entry must be a dict.")
        pid = str(item.get("part_id", "")).strip()
        if not pid:
            raise ValueError("Each demand must have a non-empty part_id.")
        plen = _finite_float(item.get("length_mm"), f"demands[{pid}].length_mm", 0.0, allow_zero=False)
        qty = _pos_int(item.get("qty"), f"demands[{pid}].qty", min_val=1)

        if plen > stock_len + 1e-9:
            n_full = int(plen // stock_len)
            rem = round(plen - n_full * stock_len, 4)
            splice_parts.append({"part_id": pid, "length_mm": plen, "qty": qty, "full_bars_per_pc": n_full, "splice_tail_mm": rem})
            warnings.append(f"SPLICE_BUTT_WELD_REQUIRED: {pid} length {plen:.1f} mm > stock {stock_len:.1f} mm ({n_full} full + {rem:.1f} mm splice).")
            for _ in range(qty):
                for _f in range(n_full):
                    pieces.append((stock_len, f"{pid}#FULL"))
                if rem > 1e-6:
                    pieces.append((rem, f"{pid}#SPLICE"))
        else:
            for _ in range(qty):
                pieces.append((plen, pid))

    # 确定性降序排列：(-长度, 零件号)
    pieces.sort(key=lambda x: (-x[0], x[1]))
    n_pcs = len(pieces)

    def _can_fit(used_mm: float, n_cuts_on_bar: int, length_mm: float) -> Tuple[bool, float]:
        add_len = length_mm if n_cuts_on_bar == 0 else (kerf + length_mm)
        if used_mm + add_len <= stock_len + 1e-9:
            return True, used_mm + add_len
        return False, used_mm

    # 1. Best-Fit Decreasing (BFD) 上界
    bfd_bars: List[Dict[str, Any]] = []
    for plen, pid in pieces:
        best_idx = -1
        best_rem = 1e18
        for idx, b in enumerate(bfd_bars):
            ok, new_used = _can_fit(b["used_mm"], len(b["cuts"]), plen)
            if ok:
                rem_after = stock_len - new_used
                if rem_after < best_rem - 1e-9:
                    best_rem = rem_after
                    best_idx = idx
        if best_idx >= 0:
            b = bfd_bars[best_idx]
            _, new_used = _can_fit(b["used_mm"], len(b["cuts"]), plen)
            b["cuts"].append((plen, pid))
            b["used_mm"] = new_used
        else:
            bfd_bars.append({"cuts": [(plen, pid)], "used_mm": plen})

    best_solution = [[list(b["cuts"]), b["used_mm"]] for b in bfd_bars]
    best_bar_count = len(best_solution)

    def _score_bars(bar_list: List[List[Any]]) -> Tuple[int, float]:
        # 主目标：最少母材根数；次目标：最大化可复用余料总长
        reusable = sum((stock_len - b[1]) for b in bar_list if (stock_len - b[1]) >= min_reusable - 1e-9)
        return (len(bar_list), -reusable)

    best_score = _score_bars(best_solution)

    # 2. 小规模实例 (<= 24 根) 执行确定性分支定界 B&B
    if 1 < n_pcs <= 24:
        suffix_sum = [0.0] * (n_pcs + 1)
        for i in range(n_pcs - 1, -1, -1):
            suffix_sum[i] = suffix_sum[i + 1] + pieces[i][0]

        cur_bars: List[List[Any]] = []  # [cuts_list, used_mm]
        nodes_visited = 0
        node_limit = 40000

        def _dfs(idx: int, prev_bar_idx: int) -> None:
            nonlocal best_solution, best_bar_count, best_score, nodes_visited
            if nodes_visited >= node_limit:
                return
            nodes_visited += 1
            if idx == n_pcs:
                sc = _score_bars(cur_bars)
                if sc < best_score:
                    best_score = sc
                    best_bar_count = len(cur_bars)
                    best_solution = [[list(b[0]), b[1]] for b in cur_bars]
                return

            # 可采纳下界剪枝
            rem_len = suffix_sum[idx]
            free_in_cur = sum(max(0.0, stock_len - b[1] - kerf) for b in cur_bars)
            extra_needed = math.ceil(max(0.0, rem_len - free_in_cur - 1e-9) / stock_len)
            if len(cur_bars) + extra_needed > best_bar_count:
                return

            plen, pid = pieces[idx]
            same_as_prev = idx > 0 and abs(plen - pieces[idx - 1][0]) < 1e-9 and pid == pieces[idx - 1][1]
            start_b = prev_bar_idx if same_as_prev else 0

            seen_used: set[float] = set()
            for b_i in range(start_b, len(cur_bars)):
                b = cur_bars[b_i]
                ok, new_used = _can_fit(b[1], len(b[0]), plen)
                if not ok:
                    continue
                u_key = round(b[1], 4)
                if u_key in seen_used:
                    continue
                seen_used.add(u_key)
                old_used = b[1]
                b[0].append((plen, pid))
                b[1] = new_used
                _dfs(idx + 1, b_i)
                b[0].pop()
                b[1] = old_used

            if len(cur_bars) + 1 <= best_bar_count:
                cur_bars.append([[(plen, pid)], plen])
                _dfs(idx + 1, len(cur_bars) - 1)
                cur_bars.pop()

        _dfs(0, 0)

    bars_out: List[Dict[str, Any]] = []
    total_part_len = 0.0
    total_kerf = 0.0
    reusable_mm = 0.0
    scrap_mm = 0.0
    reusable_cnt = 0

    for idx, (cuts, used_mm) in enumerate(best_solution, start=1):
        part_sum = sum(c[0] for c in cuts)
        bar_kerf = max(0, len(cuts) - 1) * kerf
        remnant = max(0.0, round(stock_len - used_mm, 2))
        is_reusable = remnant >= min_reusable - 1e-9
        if is_reusable:
            reusable_mm += remnant
            reusable_cnt += 1
        else:
            scrap_mm += remnant
        total_part_len += part_sum
        total_kerf += bar_kerf
        bars_out.append({
            "bar_no": idx,
            "cuts": [{"part_id": c[1], "length_mm": round(c[0], 2)} for c in cuts],
            "used_mm": round(used_mm, 2),
            "kerf_mm": round(bar_kerf, 2),
            "remnant_mm": remnant,
            "reusable_offcut": is_reusable,
        })

    bars_req = len(bars_out)
    total_stock = bars_req * stock_len
    util_pct = round((total_part_len / total_stock) * 100.0, 2) if total_stock > 0 else 0.0
    scrap_pct = round(((total_stock - total_part_len) / total_stock) * 100.0, 2) if total_stock > 0 else 0.0

    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["bar_no", "stock_length_mm", "cuts_detail", "used_mm", "kerf_mm", "remnant_mm", "reusable_offcut"])
    for b in bars_out:
        detail = " + ".join(f"{c['part_id']}:{c['length_mm']:.1f}" for c in b["cuts"])
        writer.writerow([
            b["bar_no"],
            f"{stock_len:.1f}",
            detail,
            f"{b['used_mm']:.1f}",
            f"{b['kerf_mm']:.1f}",
            f"{b['remnant_mm']:.1f}",
            "YES" if b["reusable_offcut"] else "NO",
        ])

    svg_lines: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 {max(180, 96 + len(bars_out) * 52)}" width="1120" height="{max(180, 96 + len(bars_out) * 52)}">',
        '  <rect width="100%" height="100%" fill="#ffffff"/>',
        f'  <text x="24" y="34" font-family="monospace" font-size="16" font-weight="bold" fill="#0f172a">1D CUTTING STOCK NESTING | STOCK={stock_len:.0f}mm KERF={kerf:.1f}mm | BARS={bars_req} UTIL={util_pct:.2f}%</text>',
        f'  <text x="24" y="56" font-family="monospace" font-size="12" fill="#475569">Reusable Offcuts (&gt;={min_reusable:.0f}mm): {reusable_cnt} pcs ({reusable_mm:.1f}mm) | Scrap: {scrap_mm:.1f}mm ({scrap_pct:.2f}%)</text>',
    ]
    palette = ("#2563eb", "#0891b2", "#7c3aed", "#0d9488", "#d97706")
    bar_x0 = 130.0
    bar_w = 850.0
    for b_idx, b in enumerate(bars_out):
        y_top = 78 + b_idx * 52
        svg_lines.append(
            f'  <text x="24" y="{y_top + 18}" font-family="monospace" font-size="12" fill="#0f172a">BAR #{b["bar_no"]:02d}</text>'
        )
        svg_lines.append(
            f'  <rect x="{bar_x0:.1f}" y="{y_top}" width="{bar_w:.1f}" height="28" fill="#f1f5f9" stroke="#334155" stroke-width="1"/>'
        )
        cur_mm = 0.0
        for c_idx, c in enumerate(b["cuts"]):
            cx = bar_x0 + (cur_mm / stock_len) * bar_w
            cw = max(1.0, (c["length_mm"] / stock_len) * bar_w)
            col = palette[c_idx % len(palette)]
            svg_lines.append(
                f'  <rect x="{cx:.2f}" y="{y_top + 1}" width="{cw:.2f}" height="26" fill="{col}" stroke="#ffffff" stroke-width="0.8"/>'
            )
            if cw >= 42.0:
                svg_lines.append(
                    f'  <text x="{cx + 0.5 * cw:.2f}" y="{y_top + 18}" text-anchor="middle" font-family="monospace" font-size="10" fill="#ffffff">{c["length_mm"]:.0f}</text>'
                )
            cur_mm += c["length_mm"]
            if c_idx < len(b["cuts"]) - 1 and kerf > 0.0:
                kx = bar_x0 + (cur_mm / stock_len) * bar_w
                kw = max(0.8, (kerf / stock_len) * bar_w)
                svg_lines.append(
                    f'  <rect x="{kx:.2f}" y="{y_top + 1}" width="{kw:.2f}" height="26" fill="#0f172a"/>'
                )
                cur_mm += kerf
        rem_mm = b["remnant_mm"]
        if rem_mm > 0.5:
            rx = bar_x0 + (cur_mm / stock_len) * bar_w
            rw = max(1.0, (rem_mm / stock_len) * bar_w)
            rcol = "#16a34a" if b["reusable_offcut"] else "#94a3b8"
            svg_lines.append(
                f'  <rect x="{rx:.2f}" y="{y_top + 1}" width="{rw:.2f}" height="26" fill="{rcol}" opacity="0.85"/>'
            )
            if rw >= 36.0:
                svg_lines.append(
                    f'  <text x="{rx + 0.5 * rw:.2f}" y="{y_top + 18}" text-anchor="middle" font-family="monospace" font-size="10" fill="#ffffff">{rem_mm:.0f}</text>'
                )
        svg_lines.append(
            f'  <text x="992" y="{y_top + 18}" font-family="monospace" font-size="11" fill="#334155">Rem {rem_mm:.0f}mm ({"KEEP" if b["reusable_offcut"] else "SCRAP"})</text>'
        )
    svg_lines.append("</svg>")
    svg_text = "\n".join(svg_lines) + "\n"

    return {
        "stock_length_mm": round(stock_len, 2),
        "kerf_mm": round(kerf, 2),
        "min_reusable_offcut_mm": round(min_reusable, 2),
        "bars_required": bars_req,
        "total_stock_mm": round(total_stock, 2),
        "total_part_length_mm": round(total_part_len, 2),
        "total_kerf_mm": round(total_kerf, 2),
        "utilization_pct": util_pct,
        "offcut_scrap_pct": scrap_pct,
        "reusable_offcut_mm": round(reusable_mm, 2),
        "scrap_offcut_mm": round(scrap_mm, 2),
        "reusable_offcut_count": reusable_cnt,
        "splice_required": len(splice_parts) > 0,
        "splice_parts": splice_parts,
        "warnings": warnings,
        "bars": bars_out,
        "csv_text": buf.getvalue(),
        "svg_text": svg_text,
    }


def calc_welding_wps_card(
    tube_material: str,
    sheet_or_shell_material: str,
    tube_od_mm: float,
    tube_count: int,
    tube_wall_mm: float = 2.0,
    weld_length_m: Optional[float] = None,
    process: str = "TIG",
    joint_type: str = "tube_to_tubesheet",
    strict_5alloy_mode: bool = False,
) -> Dict[str, Any]:
    """焊材消耗量核算与 TIG/SAW 焊接工艺卡 (WPS) 参考生成（支持 5 种标准材质与异种钢 ER309L 过渡控制）。"""
    m_tube = _canon_material(tube_material, "tube_material", strict_5alloy_mode=strict_5alloy_mode)
    m_base = _canon_material(sheet_or_shell_material, "sheet_or_shell_material", strict_5alloy_mode=strict_5alloy_mode)
    od = _finite_float(tube_od_mm, "tube_od_mm", 0.0, allow_zero=False)
    wt = _finite_float(tube_wall_mm, "tube_wall_mm", 0.0, allow_zero=False)
    if 2.0 * wt >= od:
        raise ValueError("tube_od_mm must exceed 2 * tube_wall_mm.")
    cnt = _pos_int(tube_count, "tube_count", min_val=1)

    proc = str(process or "TIG").strip().upper()
    if proc not in ("TIG", "SAW"):
        raise ValueError(f"Unsupported welding process {process!r}. Allowed: TIG, SAW.")

    if weld_length_m is not None:
        w_len = _finite_float(weld_length_m, "weld_length_m", 0.0, allow_zero=False)
    else:
        ends = 2 if joint_type == "tube_to_tubesheet" else 1
        w_len = cnt * ends * math.pi * (od / 1000.0)

    ss_set = {"304", "316L"}
    cs_set = {"20#", "09CrCuSb"}
    dissimilar = m_tube != m_base
    dissimilar_ss_cs = (m_tube in ss_set and m_base in cs_set) or (m_tube in cs_set and m_base in ss_set)

    if dissimilar_ss_cs:
        filler = "ER309L"
        wps_note = "异种钢过渡焊接(不锈钢<->碳钢/ND钢)：强制选用 ER309L (23Cr-12Ni) 焊丝，严控稀释率 <= 25%，层间温度 <= 150 C，防止马氏体脆化。"
    elif m_tube == "Copper" and m_base == "Copper":
        filler = "ERCu / HSCu"
        wps_note = "紫铜同质焊接：焊前预热 150~250 C，采用高纯氩保护，防未熔合与气孔。"
    elif "Copper" in (m_tube, m_base):
        filler = "ENiCu-7 / ERCuNi"
        wps_note = "铜与钢异种焊接：选用镍铜过渡焊材或铜基银钎焊，严控热输入防止渗透裂纹。"
    elif m_tube == "304" and m_base == "304":
        filler = "ER308L"
        wps_note = "304 不锈钢焊接：低线能量多道焊，层间温度 <= 150 C，防晶间腐蚀。"
    elif "316L" in (m_tube, m_base):
        filler = "ER316L"
        wps_note = "316L 焊接：采用超低碳含钼 ER316L 焊丝，背面充氩保护。"
    elif "09CrCuSb" in (m_tube, m_base):
        filler = "ER50-ND"
        wps_note = "ND钢 (09CrCuSb) 耐硫酸露点腐蚀专用焊材焊接：焊道耐蚀性与母材匹配。"
    else:
        filler = "ER70S-6" if proc == "TIG" else "H08MnA + HJ431"
        wps_note = "20# 碳钢焊接：焊前坡口清理铁锈油污，厚板 (>16mm) 适当预热 100~120 C。"

    eff = 0.92 if proc == "TIG" else 0.97
    leg_mm = max(2.5, min(6.0, wt * 1.25))
    weld_area_m2 = 0.5 * (leg_mm / 1000.0) ** 2
    rho = 0.5 * (_MAT_DENSITY[m_tube] + _MAT_DENSITY[m_base])
    deposited_kg = weld_area_m2 * w_len * rho
    consumable_kg = round(deposited_kg / eff, 2)

    needs_ar_purge = m_tube in ss_set or m_base in ss_set or filler == "ER309L"
    shielding_gas = "Ar (99.99%) 10-15 L/min" if proc == "TIG" else "Fused/Agglomerated Flux (300-350 C x 2h bake)"
    back_purge = "Ar 5-8 L/min" if (proc == "TIG" and needs_ar_purge) else "N/A"
    current_a = "95-145 A (DCEN)" if proc == "TIG" else "320-460 A (DCEP)"
    voltage_v = "11-15 V" if proc == "TIG" else "28-32 V"

    if m_tube in cs_set or m_base in cs_set:
        preheat_c = "100-150 C (if thk >= 16mm)"
    elif m_tube == "Copper":
        preheat_c = "150-250 C"
    else:
        preheat_c = "Ambient (>= 10 C)"

    if needs_ar_purge:
        interpass_c = "<= 150 C"
    else:
        interpass_c = "<= 250 C"
    inspection_claim = "按合同约定"

    card_lines = [
        "================================================================",
        f"焊接工艺评定参考卡 (WPS) - {proc} | {joint_type}",
        "================================================================",
        f"母材组合 (Base Pair) : {m_tube} <-> {m_base}" + (" [异种钢过渡]" if dissimilar else " [同质焊接]"),
        f"推荐焊材 (Filler)    : {filler}",
        f"焊接方法与效率       : {proc} (熔敷效率 {eff:.2f})",
        f"电流/电压规范        : {current_a} | {voltage_v}",
        f"保护气体/焊剂        : {shielding_gas}",
        f"背面充氩保护         : {back_purge}",
        f"预热 / 层间温度      : {preheat_c} / {interpass_c}",
        f"焊缝总长与焊角尺寸   : {w_len:.2f} m (焊角 K={leg_mm:.2f} mm)",
        f"理论净熔敷 / 焊材用量: {deposited_kg:.2f} kg / {consumable_kg:.2f} kg",
        f"工艺要点             : {wps_note}",
        f"检验声明             : {inspection_claim}",
        "================================================================",
    ]

    return {
        "tube_material": m_tube,
        "sheet_or_shell_material": m_base,
        "dissimilar_metal": dissimilar,
        "dissimilar_ss_cs_transition": dissimilar_ss_cs,
        "process": proc,
        "joint_type": joint_type,
        "filler_metal": filler,
        "deposition_efficiency": eff,
        "weld_leg_mm": round(leg_mm, 2),
        "weld_length_m": round(w_len, 2),
        "deposited_metal_kg": round(deposited_kg, 2),
        "consumable_required_kg": consumable_kg,
        "shielding_gas": shielding_gas,
        "back_purge": back_purge,
        "current_range": current_a,
        "voltage_range": voltage_v,
        "preheat_temp": preheat_c,
        "interpass_temp": interpass_c,
        "inspection_claim": inspection_claim,
        "wps_notes": wps_note,
        "card_text": "\n".join(card_lines) + "\n",
    }


def _fmt_nc(val: float, digits: int = 3) -> str:
    v = _norm_zero(val, 0.5 * (10.0 ** (-digits)))
    return f"{v:.{digits}f}"


def _nn_2opt_path(pts: List[Tuple[float, float]]) -> Tuple[List[int], float, float]:
    """从 (0,0) 出发的确定性最近邻 (NN) + 2-opt 孔群钻孔路径优化。"""
    n = len(pts)
    if n == 0:
        return [], 0.0, 0.0

    def _dist(a: Tuple[float, float], b: Tuple[float, float]) -> float:
        return math.hypot(a[0] - b[0], a[1] - b[1])

    # 未优化原始顺序总行程
    unopt = _dist((0.0, 0.0), pts[0])
    for i in range(n - 1):
        unopt += _dist(pts[i], pts[i + 1])

    # 最近邻初始化
    visited = [False] * n
    order: List[int] = []
    cur = (0.0, 0.0)
    for _ in range(n):
        best_i = -1
        best_d = 1e30
        for i in range(n):
            if visited[i]:
                continue
            d = _dist(cur, pts[i])
            if d < best_d - 1e-12:
                best_d = d
                best_i = i
        visited[best_i] = True
        order.append(best_i)
        cur = pts[best_i]

    # 确定性 2-opt（含起点 (0,0) 至首孔段）
    improved = True
    while improved and n >= 2:
        improved = False
        for i in range(n - 1):
            p_prev = (0.0, 0.0) if i == 0 else pts[order[i - 1]]
            p_i = pts[order[i]]
            for j in range(i + 1, n):
                p_j = pts[order[j]]
                p_next = pts[order[j + 1]] if j + 1 < n else None
                old_cost = _dist(p_prev, p_i) + (_dist(p_j, p_next) if p_next is not None else 0.0)
                new_cost = _dist(p_prev, p_j) + (_dist(p_i, p_next) if p_next is not None else 0.0)
                if old_cost - new_cost > 1e-9:
                    order[i : j + 1] = reversed(order[i : j + 1])
                    improved = True
                    p_i = pts[order[i]]

    opt = _dist((0.0, 0.0), pts[order[0]])
    for i in range(n - 1):
        opt += _dist(pts[order[i]], pts[order[i + 1]])

    return order, unopt, opt


def generate_cnc_drilling_gcode(
    holes: List[Dict[str, Any]],
    plate_thickness_mm: float,
    material: str = "304",
    bounds: Optional[Dict[str, Any]] = None,
    program_no: int = 1001,
    optimize_path: bool = True,
    strict_5alloy_mode: bool = False,
    enable_multi_op: bool = True,
) -> Dict[str, Any]:
    """生成带边界/孔距碰撞校验、自适应 Vc/fr 参数、NN+2-opt 路径优化与三工步(T01 G81->T02 G83->T03 G82) CNC 钻孔 .nc 程序。"""
    if not isinstance(holes, list) or len(holes) == 0:
        raise ValueError("holes must be a non-empty list of {x, y, d}.")
    thk = _finite_float(plate_thickness_mm, "plate_thickness_mm", 0.0, allow_zero=False)
    mat = _canon_material(material, "material", strict_5alloy_mode=strict_5alloy_mode)
    prog = _pos_int(program_no, "program_no", min_val=1)
    if prog > 9999:
        raise ValueError("program_no must be <= 9999.")

    norm_holes: List[Tuple[float, float, float]] = []
    for idx, h in enumerate(holes):
        if not isinstance(h, dict):
            raise ValueError(f"holes[{idx}] must be a dict.")
        hx = _finite_float(h.get("x", h.get("x_mm")), f"holes[{idx}].x")
        hy = _finite_float(h.get("y", h.get("y_mm")), f"holes[{idx}].y")
        hd = _finite_float(h.get("d", h.get("d_mm")), f"holes[{idx}].d", 0.0, allow_zero=False)
        norm_holes.append((hx, hy, hd))

    # 1. 板边界安全边距校验 (>= 2.0 mm)
    if bounds is not None:
        shape = str(bounds.get("shape", "circle")).strip().lower()
        if shape == "circle":
            cx = _finite_float(bounds.get("cx_mm", 0.0), "bounds.cx_mm")
            cy = _finite_float(bounds.get("cy_mm", 0.0), "bounds.cy_mm")
            if "radius_mm" in bounds:
                rad = _finite_float(bounds["radius_mm"], "bounds.radius_mm", 0.0, allow_zero=False)
            else:
                rad = 0.5 * _finite_float(bounds["diameter_mm"], "bounds.diameter_mm", 0.0, allow_zero=False)
            for idx, (hx, hy, hd) in enumerate(norm_holes):
                if math.hypot(hx - cx, hy - cy) + 0.5 * hd > rad - 2.0 + 1e-9:
                    raise ValueError(f"Hole #{idx} ({hx:.2f}, {hy:.2f}, D{hd:.2f}) violates circular plate margin >= 2.0 mm.")
        elif shape == "rect":
            if "width_mm" in bounds and "height_mm" in bounds:
                x0 = _finite_float(bounds.get("x_min_mm", 0.0), "bounds.x_min_mm")
                y0 = _finite_float(bounds.get("y_min_mm", 0.0), "bounds.y_min_mm")
                x1 = x0 + _finite_float(bounds["width_mm"], "bounds.width_mm", 0.0, allow_zero=False)
                y1 = y0 + _finite_float(bounds["height_mm"], "bounds.height_mm", 0.0, allow_zero=False)
            else:
                x0 = _finite_float(bounds["x_min_mm"], "bounds.x_min_mm")
                x1 = _finite_float(bounds["x_max_mm"], "bounds.x_max_mm")
                y0 = _finite_float(bounds["y_min_mm"], "bounds.y_min_mm")
                y1 = _finite_float(bounds["y_max_mm"], "bounds.y_max_mm")
            for idx, (hx, hy, hd) in enumerate(norm_holes):
                r_h = 0.5 * hd
                if hx - r_h < x0 + 2.0 - 1e-9 or hx + r_h > x1 - 2.0 + 1e-9 or hy - r_h < y0 + 2.0 - 1e-9 or hy + r_h > y1 - 2.0 + 1e-9:
                    raise ValueError(f"Hole #{idx} ({hx:.2f}, {hy:.2f}, D{hd:.2f}) violates rectangular plate margin >= 2.0 mm.")
        else:
            raise ValueError(f"Unsupported bounds.shape {shape!r}.")

    # 2. 孔间最小孔桥防干涉校验 (center_dist >= 0.5*(d1+d2) + 1.5)
    n_h = len(norm_holes)
    for i in range(n_h):
        xi, yi, di = norm_holes[i]
        for j in range(i + 1, n_h):
            xj, yj, dj = norm_holes[j]
            dist = math.hypot(xi - xj, yi - yj)
            min_req = 0.5 * (di + dj) + 1.5
            if dist < min_req - 1e-9:
                raise ValueError(f"Hole overlap/bridge violation between holes #{i} and #{j}: dist={dist:.2f} mm < required {min_req:.2f} mm.")

    # 3. 材质自适应线速度 Vc (m/min) 与每转进给 fr (mm/rev)
    vc_fr_table = {
        "Copper": (38.0, 0.16),
        "20#": (26.0, 0.14),
        "09CrCuSb": (20.0, 0.11),
        "304": (14.0, 0.09),
        "316L": (14.0, 0.09),
    }
    vc_m_min, fr_mm_rev = vc_fr_table[mat]

    def _calc_sf(dia_mm: float, scale_v: float = 1.0, scale_f: float = 1.0) -> Tuple[int, int]:
        s_raw = (1000.0 * vc_m_min * scale_v) / (math.pi * dia_mm)
        s_rpm = int(round(max(350.0, min(3000.0, s_raw))))
        f_mm = int(round(max(35.0, min(480.0, s_rpm * fr_mm_rev * scale_f))))
        return s_rpm, f_mm

    groups: Dict[float, List[Tuple[float, float]]] = {}
    for hx, hy, hd in norm_holes:
        dk = round(hd, 3)
        groups.setdefault(dk, []).append((hx, hy))

    z_safe = 25.0
    r_plane = 3.0
    z_depth = -(thk + 4.0)

    total_unopt = 0.0
    total_opt = 0.0
    total_feed_time_min = 0.0
    ordered_all: List[Dict[str, float]] = []
    tool_summaries: List[Dict[str, Any]] = []
    body_lines: List[str] = []

    if enable_multi_op:
        # 预先按组计算优化路径（使定心/深钻/倒角三工步按一致的最小空行程巡游）
        group_orders: List[Tuple[float, List[Tuple[float, float]], List[int], float, float]] = []
        all_pts_flat: List[Tuple[float, float]] = []
        for d_grp in sorted(groups.keys()):
            pts = groups[d_grp]
            order, unopt_d, opt_d = _nn_2opt_path(pts)
            if not optimize_path:
                order = list(range(len(pts)))
                opt_d = unopt_d
            total_unopt += unopt_d
            total_opt += opt_d
            group_orders.append((d_grp, pts, order, unopt_d, opt_d))
            for o_i in order:
                all_pts_flat.append(pts[o_i])

        # 工步 1: T01 中心点孔钻 (G81 定心 Z=-2.5mm)
        s_spot, f_spot = _calc_sf(10.0, scale_v=1.0, scale_f=0.8)
        z_spot = -2.5
        body_lines.append("T01 M06 (SPOT CENTER DRILL D=10.00MM)")
        body_lines.append("G54 G00 X0.000 Y0.000")
        body_lines.append(f"G43 Z{_fmt_nc(z_safe, 3)} H01 M03 S{s_spot} M08")
        body_lines.append(
            f"G98 G81 X{_fmt_nc(all_pts_flat[0][0], 3)} Y{_fmt_nc(all_pts_flat[0][1], 3)} "
            f"Z{_fmt_nc(z_spot, 3)} R{_fmt_nc(r_plane, 3)} F{f_spot}"
        )
        for px, py in all_pts_flat[1:]:
            body_lines.append(f"X{_fmt_nc(px, 3)} Y{_fmt_nc(py, 3)}")
        body_lines.append("G80")
        body_lines.append(f"G00 Z{_fmt_nc(z_safe, 3)} M09")
        total_feed_time_min += (len(all_pts_flat) * (r_plane - z_spot)) / f_spot
        tool_summaries.append({
            "tool": "T01",
            "operation": "SPOT_DRILL",
            "hole_dia_mm": 10.0,
            "hole_count": len(all_pts_flat),
            "cycle": "G81",
            "spindle_rpm": s_spot,
            "feed_mm_min": f_spot,
            "peck_q_mm": 0.0,
        })

        # 工步 2: T02.. 麻花钻深孔啄钻 (G83 自适应 Vc/fr)
        for g_idx, (d_grp, pts, order, _u, _o) in enumerate(group_orders, start=2):
            s_rpm, f_mm_min = _calc_sf(d_grp)
            q_peck = round(min(6.0, max(2.0, 0.5 * d_grp)), 2)
            t_tag = f"T{g_idx:02d}"
            h_tag = f"H{g_idx:02d}"
            body_lines.append(f"{t_tag} M06 (TWIST DRILL D={d_grp:.2f}MM)")
            body_lines.append("G54 G00 X0.000 Y0.000")
            body_lines.append(f"G43 Z{_fmt_nc(z_safe, 3)} {h_tag} M03 S{s_rpm} M08")
            first_pt = pts[order[0]]
            body_lines.append(
                f"G98 G83 X{_fmt_nc(first_pt[0], 3)} Y{_fmt_nc(first_pt[1], 3)} "
                f"Z{_fmt_nc(z_depth, 3)} R{_fmt_nc(r_plane, 3)} Q{_fmt_nc(q_peck, 2)} F{f_mm_min}"
            )
            ordered_all.append({"x": _norm_zero(first_pt[0]), "y": _norm_zero(first_pt[1]), "d": d_grp})
            for o_i in order[1:]:
                pt = pts[o_i]
                body_lines.append(f"X{_fmt_nc(pt[0], 3)} Y{_fmt_nc(pt[1], 3)}")
                ordered_all.append({"x": _norm_zero(pt[0]), "y": _norm_zero(pt[1]), "d": d_grp})
            body_lines.append("G80")
            body_lines.append(f"G00 Z{_fmt_nc(z_safe, 3)} M09")
            total_feed_time_min += (len(pts) * (r_plane - z_depth)) / f_mm_min
            tool_summaries.append({
                "tool": t_tag,
                "operation": "PECK_DRILL",
                "hole_dia_mm": d_grp,
                "hole_count": len(pts),
                "cycle": "G83",
                "spindle_rpm": s_rpm,
                "feed_mm_min": f_mm_min,
                "peck_q_mm": q_peck,
            })

        # 工步 3: 末道倒角/铰孔 (G82 P200)
        t_ch_idx = len(group_orders) + 2
        d_ch = max(12.0, round(max(groups.keys()) + 2.0, 2))
        s_ch, f_ch = _calc_sf(d_ch, scale_v=0.6, scale_f=0.75)
        z_ch = -1.5
        t_ch_tag = f"T{t_ch_idx:02d}"
        h_ch_tag = f"H{t_ch_idx:02d}"
        body_lines.append(f"{t_ch_tag} M06 (CHAMFER/REAM D={d_ch:.2f}MM)")
        body_lines.append("G54 G00 X0.000 Y0.000")
        body_lines.append(f"G43 Z{_fmt_nc(z_safe, 3)} {h_ch_tag} M03 S{s_ch} M08")
        body_lines.append(
            f"G98 G82 X{_fmt_nc(all_pts_flat[0][0], 3)} Y{_fmt_nc(all_pts_flat[0][1], 3)} "
            f"Z{_fmt_nc(z_ch, 3)} R{_fmt_nc(r_plane, 3)} P200 F{f_ch}"
        )
        for px, py in all_pts_flat[1:]:
            body_lines.append(f"X{_fmt_nc(px, 3)} Y{_fmt_nc(py, 3)}")
        body_lines.append("G80")
        body_lines.append(f"G00 Z{_fmt_nc(z_safe, 3)} M09")
        total_feed_time_min += (len(all_pts_flat) * (r_plane - z_ch)) / f_ch + len(all_pts_flat) * (0.2 / 60.0)
        tool_summaries.append({
            "tool": t_ch_tag,
            "operation": "CHAMFER_REAM",
            "hole_dia_mm": d_ch,
            "hole_count": len(all_pts_flat),
            "cycle": "G82",
            "spindle_rpm": s_ch,
            "feed_mm_min": f_ch,
            "peck_q_mm": 0.0,
        })
    else:
        for t_idx, d_grp in enumerate(sorted(groups.keys()), start=1):
            pts = groups[d_grp]
            order, unopt_d, opt_d = _nn_2opt_path(pts)
            if not optimize_path:
                order = list(range(len(pts)))
                opt_d = unopt_d

            s_rpm, f_mm_min = _calc_sf(d_grp)
            cycle_code = "G81" if thk <= 1.5 * d_grp else "G83"
            q_peck = round(min(6.0, max(2.0, 0.5 * d_grp)), 2)

            total_unopt += unopt_d
            total_opt += opt_d
            stroke_per_hole = (r_plane - z_depth)
            total_feed_time_min += (len(pts) * stroke_per_hole) / f_mm_min

            body_lines.append(f"T{t_idx:02d} M06 (DRILL D={d_grp:.2f}MM)")
            body_lines.append("G54 G00 X0.000 Y0.000")
            body_lines.append(f"G43 Z{_fmt_nc(z_safe, 3)} H{t_idx:02d} M03 S{s_rpm} M08")

            first_pt = pts[order[0]]
            if cycle_code == "G83":
                body_lines.append(
                    f"G98 G83 X{_fmt_nc(first_pt[0], 3)} Y{_fmt_nc(first_pt[1], 3)} "
                    f"Z{_fmt_nc(z_depth, 3)} R{_fmt_nc(r_plane, 3)} Q{_fmt_nc(q_peck, 2)} F{f_mm_min}"
                )
            else:
                body_lines.append(
                    f"G98 G81 X{_fmt_nc(first_pt[0], 3)} Y{_fmt_nc(first_pt[1], 3)} "
                    f"Z{_fmt_nc(z_depth, 3)} R{_fmt_nc(r_plane, 3)} F{f_mm_min}"
                )
            ordered_all.append({"x": _norm_zero(first_pt[0]), "y": _norm_zero(first_pt[1]), "d": d_grp})

            for o_i in order[1:]:
                pt = pts[o_i]
                body_lines.append(f"X{_fmt_nc(pt[0], 3)} Y{_fmt_nc(pt[1], 3)}")
                ordered_all.append({"x": _norm_zero(pt[0]), "y": _norm_zero(pt[1]), "d": d_grp})

            body_lines.append("G80")
            body_lines.append(f"G00 Z{_fmt_nc(z_safe, 3)} M09")
            tool_summaries.append({
                "tool": f"T{t_idx:02d}",
                "operation": "DRILL",
                "hole_dia_mm": d_grp,
                "hole_count": len(pts),
                "cycle": cycle_code,
                "spindle_rpm": s_rpm,
                "feed_mm_min": f_mm_min,
                "peck_q_mm": q_peck if cycle_code == "G83" else 0.0,
            })

    saved_pct = round(((total_unopt - total_opt) / total_unopt) * 100.0, 2) if total_unopt > 1e-9 else 0.0
    rapid_time_min = (total_opt * (3.0 if enable_multi_op else 1.0)) / 10000.0
    dwell_retract_min = n_h * (0.045 if enable_multi_op else 0.025)
    cycle_min = round(rapid_time_min + total_feed_time_min + dwell_retract_min, 2)

    tool_list_str = ", ".join(
        f"{t['tool']}={t['operation']}_D{t['hole_dia_mm']:.1f}_{t['cycle']}" for t in tool_summaries
    )
    lines: List[str] = [
        "%",
        f"O{prog:04d} (OPENHX-STUDIO CNC DRILLING - MAT={mat} THK={thk:.1f}MM)",
        f"(TOOL LIST: {tool_list_str})",
        f"(EST_CYCLE_TIME_MIN={cycle_min:.2f})",
        "G90 G21 G17 G40 G49 G80",
        *body_lines,
        "M05",
        "G28 G91 Z0",
        "G90",
        "M30",
        "%",
    ]

    return {
        "program_no": prog,
        "material": mat,
        "plate_thickness_mm": round(thk, 2),
        "hole_count": n_h,
        "multi_op": enable_multi_op,
        "z_safe_mm": z_safe,
        "r_plane_mm": r_plane,
        "z_depth_mm": round(z_depth, 3),
        "unoptimized_travel_mm": round(total_unopt, 2),
        "optimized_travel_mm": round(total_opt, 2),
        "travel_saved_pct": max(0.0, saved_pct),
        "estimated_cycle_min": cycle_min,
        "tools": tool_summaries,
        "ordered_holes": ordered_all,
        "gcode_text": "\n".join(lines) + "\n",
    }


def parse_and_validate_gcode(
    gcode_text: str,
    expected_holes: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """解析并校验 Fanuc CNC 钻孔 .nc 程序语法、安全平面、多工步固定循环闭环及孔坐标一致性。"""
    errors: List[str] = []
    if not gcode_text or not gcode_text.isascii():
        return {"valid": False, "errors": ["G-Code must be non-empty ASCII."], "holes_parsed": 0, "total_cycle_hits": 0, "tools": [], "est_cycle_time_min": 0.0, "coords": []}

    if "-0.000" in gcode_text or "NaN" in gcode_text or "Infinity" in gcode_text:
        errors.append("Forbidden -0.000 or NaN/Infinity token found in G-Code.")

    lines = [ln.strip() for ln in gcode_text.splitlines() if ln.strip()]
    if not lines or lines[0] != "%" or lines[-1] != "%":
        errors.append("Missing '%' start/end tape delimiters.")
    if not any(ln.startswith("O") for ln in lines):
        errors.append("Missing Fanuc program number Oxxxx.")
    if not any("G90" in ln and "G21" in ln for ln in lines):
        errors.append("Missing G90 G21 metric absolute mode header.")
    if not any("M30" in ln for ln in lines):
        errors.append("Missing M30 program end.")

    est_cycle_time_min = 0.0
    m_est = re.search(r"EST_CYCLE_TIME_MIN=([\d.]+)", gcode_text)
    if m_est:
        est_cycle_time_min = float(m_est.group(1))

    in_cycle = False
    cycle_count = 0
    g80_count = 0
    current_tool = "T01"
    tools_seen: List[str] = []
    all_hits: List[Tuple[float, float]] = []
    unique_coords: List[Tuple[float, float]] = []
    seen_keys: set[Tuple[float, float]] = set()

    for ln in lines:
        code_part = re.sub(r"\(.*?\)", "", ln).strip()
        if not code_part:
            continue
        m_tool = re.search(r"\b(T\d{2})\b", code_part)
        if m_tool:
            current_tool = m_tool.group(1)
            if current_tool not in tools_seen:
                tools_seen.append(current_tool)
        if "G83" in code_part or "G82" in code_part or "G81" in code_part:
            in_cycle = True
            cycle_count += 1
        elif "G80" in code_part:
            in_cycle = False
            g80_count += 1
            continue

        if in_cycle:
            mx = re.search(r"X([-+]?\d+(?:\.\d+)?)", code_part)
            my = re.search(r"Y([-+]?\d+(?:\.\d+)?)", code_part)
            if mx and my:
                pt = (float(mx.group(1)), float(my.group(1)))
                all_hits.append(pt)
                key = (round(pt[0], 3), round(pt[1], 3))
                if key not in seen_keys:
                    seen_keys.add(key)
                    unique_coords.append(pt)

    if cycle_count == 0:
        errors.append("No G81/G82/G83 drilling cycle found.")
    if g80_count < cycle_count:
        errors.append("Unclosed drilling cycle (missing G80 cancel).")

    if expected_holes is not None:
        if len(unique_coords) != len(expected_holes):
            errors.append(f"Parsed unique hole count {len(unique_coords)} != expected {len(expected_holes)}.")
        else:
            exp_pts = [(float(h.get("x", h.get("x_mm"))), float(h.get("y", h.get("y_mm")))) for h in expected_holes]
            unmatched = 0
            used = [False] * len(exp_pts)
            for cx, cy in unique_coords:
                hit = -1
                for idx, (ex, ey) in enumerate(exp_pts):
                    if not used[idx] and math.hypot(cx - ex, cy - ey) < 0.01:
                        hit = idx
                        break
                if hit >= 0:
                    used[hit] = True
                else:
                    unmatched += 1
            if unmatched > 0:
                errors.append(f"{unmatched} drilled coordinate(s) did not match expected hole layout.")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "holes_parsed": len(unique_coords),
        "total_cycle_hits": len(all_hits),
        "cycle_count": cycle_count,
        "tools": tools_seen,
        "est_cycle_time_min": est_cycle_time_min,
        "coords": [{"x": c[0], "y": c[1]} for c in unique_coords],
    }


def generate_pressure_test_record(
    equipment_name: str,
    design_pressure_mpa: float,
    test_mode: str = "hydrostatic",
    tube_material: str = "304",
    shell_material: str = "304",
    equipment_type: str = "general",
    hold_minutes: int = 30,
    strict_5alloy_mode: bool = False,
) -> Dict[str, Any]:
    """生成双模式（水压试验 / 气密煤油渗漏试验）试压保压记录表模板。"""
    p_mpa = _finite_float(design_pressure_mpa, "design_pressure_mpa", 0.0, allow_zero=True)
    hold = _pos_int(hold_minutes, "hold_minutes", min_val=30)
    m_tube = _canon_material(tube_material, "tube_material", strict_5alloy_mode=strict_5alloy_mode)
    m_shell = _canon_material(shell_material, "shell_material", strict_5alloy_mode=strict_5alloy_mode)
    mode = str(test_mode or "hydrostatic").strip().lower()
    if mode not in ("hydrostatic", "pneumatic_leak"):
        raise ValueError(f"Unsupported test_mode {test_mode!r}. Allowed: hydrostatic, pneumatic_leak.")

    is_micro = p_mpa < 0.1
    has_austenitic_ss = "304" in (m_tube, m_shell) or "316L" in (m_tube, m_shell)
    inspection_claim = "按合同约定"

    if mode == "hydrostatic":
        test_p_mpa = round(max(0.05, p_mpa * 1.25), 3)
        if has_austenitic_ss:
            medium = "洁净工业水 (不锈钢设备 Cl- <= 25 mg/L)"
            chloride_limit = "Cl- <= 25 mg/L"
        else:
            medium = "洁净工业水 (常温 >= 5 C)"
            chloride_limit = "N/A (CS/ND/Copper)"
        acceptance = f"保压 >= {hold} min 期间无渗漏、无可见变形、压力表无压降；检验等级：{inspection_claim}"
    else:
        test_p_mpa = round(max(0.005, p_mpa * 1.10), 4)
        medium = "干燥无油压缩空气 / 氮气 (N2) 皂水检漏 或 焊缝煤油渗漏"
        chloride_limit = "N/A (Dry Gas / Kerosene)"
        acceptance = f"常微压 (<0.1 MPa) 保压 >= {hold} min 皂膜无气泡 / 煤油白粉无油渍渗出；检验等级：{inspection_claim}"

    scope_note = (
        "常压/微正压设备 (< 0.1 MPa / 100 kPa 非特种承压监管范围)"
        if is_micro
        else "设计压力 >= 0.1 MPa：仅作车间预试压记录参考，法定承压容器监检与耐压试验须以持证设计图及监管规范为准"
    )

    lines = [
        "====================================================================",
        f"压力与密封性试验保压记录表 ({'水压试验' if mode == 'hydrostatic' else '气密/煤油渗漏试验'})",
        "====================================================================",
        f"设备名称/图号    : {equipment_name}",
        f"设备类别 / 材质  : {equipment_type} | 管侧: {m_tube} / 壳侧: {m_shell}",
        f"设计压力         : {p_mpa:.4f} MPa ({p_mpa * 1000.0:.2f} kPa)",
        f"试验压力         : {test_p_mpa:.4f} MPa ({test_p_mpa * 1000.0:.2f} kPa)",
        f"试验介质与水质   : {medium}",
        f"氯离子控制指标   : {chloride_limit}",
        f"保压时间要求     : >= {hold} min",
        f"适用边界说明     : {scope_note}",
        f"检验标准声明     : {inspection_claim}",
        "--------------------------------------------------------------------",
        "压力表编号 / 量程: [ Gauge ID: _________ | Range: _________ MPa | 检定有效期: _________ ]",
        "环境温度 / 介质温度: [ Ambient: _____ C | Medium: _____ C ]",
        "分段保压记录     : 0 min [ ____ MPa ] -> 15 min [ ____ MPa ] -> 30 min [ ____ MPa ]",
        f"验收结论         : {acceptance}",
        "--------------------------------------------------------------------",
        "制造厂质检员签字 : ___________________   日期: ____-__-__",
        "买方/第三方见证  : ___________________   日期: ____-__-__",
        "====================================================================",
    ]

    return {
        "equipment_name": str(equipment_name),
        "equipment_type": str(equipment_type),
        "test_mode": mode,
        "design_pressure_mpa": round(p_mpa, 4),
        "test_pressure_mpa": test_p_mpa,
        "hold_minutes": hold,
        "is_micro_pressure": is_micro,
        "stainless_chloride_limit": chloride_limit,
        "test_medium": medium,
        "scope_note": scope_note,
        "inspection_claim": inspection_claim,
        "record_text": "\n".join(lines) + "\n",
    }


def generate_caliper_gauge_card(
    equipment_type: str = "coil",
    specs: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """生成车间现场卡尺实测公差带与 GO/NO-GO 检具卡（含五国法兰防撞栓预警）。"""
    sp = dict(specs or {})
    items: List[Dict[str, Any]] = []

    def _add(name: str, nom: float, plus_t: float, minus_t: float, tool: str, note: str) -> None:
        items.append({
            "item": name,
            "nominal_mm": round(nom, 2),
            "tol_plus_mm": round(plus_t, 2),
            "tol_minus_mm": round(minus_t, 2),
            "go_min_mm": round(nom + minus_t, 2),
            "no_go_max_mm": round(nom + plus_t, 2),
            "gauge_tool": tool,
            "note": note,
        })

    if "ts_hole_mm" in sp:
        _add("管板管孔 (Tubesheet Hole)", float(sp["ts_hole_mm"]), 0.15, 0.0, "塞规 / 内径千分尺", "胀焊前严格止通规检测")
    if "bf_hole_mm" in sp:
        _add("折流板管孔 (Baffle Hole)", float(sp["bf_hole_mm"]), 0.30, 0.0, "游标卡尺 / 塞规", "防穿管卡阻与偏振")
    if "flange_od_mm" in sp:
        _add("接管法兰外径 (Flange OD)", float(sp["flange_od_mm"]), 1.0, -1.0, "钢卷尺 / 外卡尺", "核对 GOST/EN/ANSI 差异")
    if "pcd_mm" in sp:
        _add("螺栓孔中心圆 (PCD)", float(sp["pcd_mm"]), 0.5, -0.5, "游标卡尺 (弦距反算)", "现场障碍时量邻孔距反算")
    if "bolt_hole_mm" in sp:
        _add("法兰螺栓孔径 (Bolt Hole)", float(sp["bolt_hole_mm"]), 0.5, 0.0, "数显卡尺", "防 JIS 23mm / EN 22mm 混用")

    for key, label in (("a_len_mm", "外框总长 A"), ("b_height_mm", "外框总高 B"), ("c_frame_mm", "进风框厚 C"), ("d_nozzle_pitch_mm", "接管中心距 D")):
        if key in sp:
            _add(label, float(sp[key]), 1.5, -1.5, "钢卷尺 / 激光测距", "无图纸 1:1 现场替换基准")

    if not items:
        # 默认通用检具基准
        _add("管板管孔 (Tubesheet Hole)", 21.6, 0.15, 0.0, "塞规 / 内径千分尺", "基准示例 (+0.15/0)")
        _add("折流板管孔 (Baffle Hole)", 21.8, 0.30, 0.0, "游标卡尺 / 塞规", "基准示例 (+0.30/0)")
        _add("接管法兰外径 (Flange OD)", 220.0, 1.0, -1.0, "卡尺", "基准示例 (±1.0)")
        _add("螺栓孔中心圆 (PCD)", 180.0, 0.5, -0.5, "游标卡尺", "基准示例 (±0.5)")
        _add("法兰螺栓孔径 (Bolt Hole)", 18.0, 0.5, 0.0, "数显卡尺", "基准示例 (+0.5/0)")
        _add("接管中心距 D", 720.0, 1.5, -1.5, "钢卷尺", "基准示例 (±1.5)")

    trap_warnings = [
        "GOST 33259 Row 1 OD is 5 mm smaller than EN 1092-1 at DN32-DN200 PN16; measure OD directly with caliper.",
        "DN65 PN16 uses 8 bolt holes in modern EN 1092-1 / HG/T 20592-2009 vs 4 bolt holes in legacy HG 20592-97 / JB/T 81.",
        "ANSI 3-inch Class 150 uses 4 bolts whereas EN/HG/JIS/GOST DN80 use 8 bolts.",
        "DN150 ANSI Class 150 PCD (241.3 mm) differs by 1.3 mm from EN/GOST/JIS (240.0 mm); do not force bolts.",
    ]

    lines = [
        "====================================================================",
        f"现场卡尺实测与 GO/NO-GO 公差带检具卡 ({equipment_type})",
        "====================================================================",
        f"{'检测项目':<28} {'公称mm':>8} {'通端GO':>8} {'止端NOGO':>9} {'量具'}",
        "--------------------------------------------------------------------",
    ]
    for it in items:
        lines.append(
            f"{it['item']:<26} {it['nominal_mm']:>8.2f} {it['go_min_mm']:>8.2f} {it['no_go_max_mm']:>9.2f}  {it['gauge_tool']}"
        )
    lines.append("--------------------------------------------------------------------")
    lines.append("五国法兰防撞栓强制复核提示:")
    for w in trap_warnings:
        lines.append(f"  - {w}")
    lines.append("检验声明: 按合同约定")
    lines.append("====================================================================")

    return {
        "equipment_type": str(equipment_type),
        "items": items,
        "trap_warnings": trap_warnings,
        "inspection_claim": "按合同约定",
        "card_text": "\n".join(lines) + "\n",
    }


def generate_skip_welding_plan(
    holes: List[Dict[str, Any]],
    pass_count: int = 1,
    interpass_max_c: float = 150.0,
    ring_count: int = 2,
) -> Dict[str, Any]:
    """生成管板-换热管对称分象限跳焊工艺路径 (Q1->Q3->Q2->Q4，外环向内环交错跳焊，输出矢量 SVG 图与顺序)。"""
    if not isinstance(holes, list) or len(holes) == 0:
        raise ValueError("holes must be a non-empty list of {x, y, d}.")
    n_pass = _pos_int(pass_count, "pass_count", min_val=1)
    n_ring = _pos_int(ring_count, "ring_count", min_val=1)
    t_inter = _finite_float(interpass_max_c, "interpass_max_c", 0.0, allow_zero=False)

    pts: List[Tuple[float, float, float]] = []
    for idx, h in enumerate(holes):
        hx = _finite_float(h.get("x", h.get("x_mm")), f"holes[{idx}].x")
        hy = _finite_float(h.get("y", h.get("y_mm")), f"holes[{idx}].y")
        hd = _finite_float(h.get("d", h.get("d_mm", 19.0)), f"holes[{idx}].d", 0.0, allow_zero=False)
        pts.append((hx, hy, hd))

    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    radii = [math.hypot(p[0] - cx, p[1] - cy) for p in pts]
    r_max = max(max(radii), 1e-6)

    # 分区与分层：外环优先 (ring=0 为最外环)，同环按 Q1 -> Q3 -> Q2 -> Q4 对角线对称交错跳焊
    quad_order = ("Q1", "Q3", "Q2", "Q4")
    buckets: Dict[Tuple[int, str], List[Tuple[float, float, float, float, float]]] = {}
    quad_counts = {q: 0 for q in quad_order}

    for (hx, hy, hd), rad in zip(pts, radii):
        dx = hx - cx
        dy = hy - cy
        if dx >= -1e-9 and dy >= -1e-9:
            q = "Q1"
        elif dx < -1e-9 and dy < -1e-9:
            q = "Q3"
        elif dx < -1e-9 and dy >= -1e-9:
            q = "Q2"
        else:
            q = "Q4"
        quad_counts[q] += 1
        # ring_idx: 0=最外环, n_ring-1=内环
        ring_idx = min(n_ring - 1, max(0, int((1.0 - min(1.0, rad / r_max)) * n_ring)))
        ang = math.atan2(dy, dx)
        buckets.setdefault((ring_idx, q), []).append((hx, hy, hd, rad, ang))

    for k in buckets:
        buckets[k].sort(key=lambda item: (-item[3], item[4]))

    ordered_pts: List[Tuple[int, str, float, float, float]] = []
    for ring_idx in range(n_ring):
        ring_buckets = {q: list(buckets.get((ring_idx, q), [])) for q in quad_order}
        while any(ring_buckets[q] for q in quad_order):
            for q in quad_order:
                if ring_buckets[q]:
                    hx, hy, hd, _rad, _ang = ring_buckets[q].pop(0)
                    ordered_pts.append((ring_idx + 1, q, hx, hy, hd))

    sequence: List[Dict[str, Any]] = []
    step_no = 0
    prev_xy: Optional[Tuple[float, float]] = None
    jumps: List[float] = []
    for p_no in range(1, n_pass + 1):
        for ring_no, q, hx, hy, hd in ordered_pts:
            step_no += 1
            j_dist = round(math.hypot(hx - prev_xy[0], hy - prev_xy[1]), 2) if prev_xy is not None else 0.0
            if prev_xy is not None:
                jumps.append(j_dist)
            sequence.append({
                "step": step_no,
                "pass_no": p_no,
                "ring": ring_no,
                "quadrant": q,
                "x_mm": round(hx, 3),
                "y_mm": round(hy, 3),
                "d_mm": round(hd, 2),
                "jump_from_prev_mm": j_dist,
            })
            prev_xy = (hx, hy)

    avg_jump = round(sum(jumps) / len(jumps), 2) if jumps else 0.0
    min_jump = round(min(jumps), 2) if jumps else 0.0

    # 生成纯 ASCII 矢量跳焊路径 SVG 图
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    span = max(max(xs) - min(xs), max(ys) - min(ys), 100.0)
    margin = 0.16 * span
    vb_w = 760.0
    scale = (vb_w - 160.0) / (span + 2.0 * margin)
    tx = lambda x: 380.0 + (x - cx) * scale
    ty = lambda y: 380.0 - (y - cy) * scale

    q_colors = {"Q1": "#2563eb", "Q3": "#dc2626", "Q2": "#059669", "Q4": "#d97706"}
    svg_lines: List[str] = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 790" width="760" height="790">',
        '  <rect width="100%" height="100%" fill="#ffffff"/>',
        f'  <text x="24" y="34" font-family="monospace" font-size="16" font-weight="bold" fill="#0f172a">SYMMETRIC SKIP-WELD PLAN (Q1-&gt;Q3-&gt;Q2-&gt;Q4) | JOINTS={len(pts)} PASSES={n_pass}</text>',
        f'  <text x="24" y="56" font-family="monospace" font-size="12" fill="#475569">Interpass Max: {t_inter:.0f}C | Avg Jump: {avg_jump:.1f}mm | Q1:{quad_counts["Q1"]} Q3:{quad_counts["Q3"]} Q2:{quad_counts["Q2"]} Q4:{quad_counts["Q4"]}</text>',
        f'  <circle cx="380.0" cy="380.0" r="{(r_max + 20.0) * scale:.1f}" fill="#f8fafc" stroke="#334155" stroke-width="1.5"/>',
        '  <line x1="70" y1="380" x2="690" y2="380" stroke="#cbd5e1" stroke-dasharray="6,4" stroke-width="1"/>',
        '  <line x1="380" y1="80" x2="380" y2="680" stroke="#cbd5e1" stroke-dasharray="6,4" stroke-width="1"/>',
    ]

    first_pass = [s for s in sequence if s["pass_no"] == 1]
    for i in range(len(first_pass) - 1):
        a, b = first_pass[i], first_pass[i + 1]
        svg_lines.append(
            f'  <line x1="{tx(a["x_mm"]):.1f}" y1="{ty(a["y_mm"]):.1f}" x2="{tx(b["x_mm"]):.1f}" y2="{ty(b["y_mm"]):.1f}" stroke="#94a3b8" stroke-width="0.9" stroke-dasharray="3,3"/>'
        )
    for item in first_pass:
        px, py = tx(item["x_mm"]), ty(item["y_mm"])
        pr = max(4.5, min(14.0, 0.5 * item["d_mm"] * scale))
        col = q_colors[item["quadrant"]]
        svg_lines.append(
            f'  <circle cx="{px:.1f}" cy="{py:.1f}" r="{pr:.1f}" fill="{col}" fill-opacity="0.22" stroke="{col}" stroke-width="1.4"/>'
        )
        if len(first_pass) <= 80 or item["step"] <= 16:
            svg_lines.append(
                f'  <text x="{px:.1f}" y="{py + 3:.1f}" text-anchor="middle" font-family="monospace" font-size="8" fill="#0f172a">{item["step"]}</text>'
            )

    svg_lines.extend([
        '  <text x="640" y="105" font-family="monospace" font-size="12" fill="#2563eb">Q1 (+,+)</text>',
        '  <text x="90" y="105" font-family="monospace" font-size="12" fill="#059669">Q2 (-,+)</text>',
        '  <text x="90" y="665" font-family="monospace" font-size="12" fill="#dc2626">Q3 (-,-)</text>',
        '  <text x="640" y="665" font-family="monospace" font-size="12" fill="#d97706">Q4 (+,-)</text>',
        '  <text x="24" y="766" font-family="monospace" font-size="11" fill="#334155">SEQ: Diagonal Q1 -> Q3 -> Q2 -> Q4 outer-to-inner to minimize thermal distortion.</text>',
        '</svg>',
    ])

    dxf_entities = [
        {"layer": "WELD_SEQ", "step": it["step"], "quadrant": it["quadrant"], "x_mm": it["x_mm"], "y_mm": it["y_mm"], "d_mm": it["d_mm"]}
        for it in first_pass
    ]

    return {
        "quadrant_order": list(quad_order),
        "total_joints": len(pts),
        "pass_count": n_pass,
        "ring_count": n_ring,
        "interpass_max_c": round(t_inter, 1),
        "quadrant_counts": quad_counts,
        "min_jump_mm": min_jump,
        "avg_jump_mm": avg_jump,
        "sequence": sequence,
        "dxf_entities": dxf_entities,
        "svg_text": "\n".join(svg_lines) + "\n",
    }
