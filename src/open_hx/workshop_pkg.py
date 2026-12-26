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
    al_set = {"Al1060", "Al1100", "Al3003"}
    ni_set = {"Hastelloy C-276", "Inconel 625"}
    dissimilar = m_tube != m_base
    dissimilar_ss_cs = (m_tube in ss_set and m_base in cs_set) or (m_tube in cs_set and m_base in ss_set)

    if dissimilar_ss_cs:
        filler = "ER309L"
        wps_note = "异种钢过渡焊接(不锈钢<->碳钢/ND钢)：强制选用 ER309L (23Cr-12Ni) 焊丝，严控稀释率 <= 25%，层间温度 <= 150 C，防止马氏体脆化。"
    elif m_tube == "TA2" or m_base == "TA2":
        if m_tube == "TA2" and m_base == "TA2":
            filler = "ERTi-2"
            wps_note = "工业纯钛 TA2 同质焊接：高纯氩(99.999%)双面及拖罩保护，焊道严格控制银白/淡黄色无氧化。"
        else:
            filler = "ERTi-2 (Explosion-Clad / Mechanical Roll)"
            wps_note = "钛与异种钢不可直接熔焊（防脆性 Fe-Ti 金属间化合物）：须采用钛复合板过渡焊接或胀接+密封焊。"
    elif m_tube in al_set or m_base in al_set:
        if m_tube in al_set and m_base in al_set:
            filler = "ER4043" if "Al3003" in (m_tube, m_base) else "ER1100"
            wps_note = "铝合金焊接/钎焊：AC-TIG 交流高频引弧或真空/氮气保护钎焊，焊前严格去除氧化膜。"
        else:
            filler = "Brazed Transition / Mechanical Expand"
            wps_note = "铝与钢/铜异种连接严禁直接熔焊：须采用钎焊过渡或机械胀接工艺。"
    elif "Hastelloy C-276" in (m_tube, m_base):
        filler = "ERNiCrMo-4"
        wps_note = "哈氏合金 C-276 焊接：选用 ERNiCrMo-4 焊丝，低线能量、层间温度 <= 100 C 防碳化物析出。"
    elif "Inconel 625" in (m_tube, m_base):
        filler = "ERNiCrMo-3"
        wps_note = "Inconel 625 镍基合金（含异种过渡）焊接：选用 ERNiCrMo-3 焊丝，高纯氩背面保护，防热裂纹。"
    elif "2205" in (m_tube, m_base):
        filler = "ER2209" if (m_tube == "2205" and m_base == "2205") else "ER2209 / ER309L"
        wps_note = "2205 双相不锈钢焊接：选用 ER2209 过镍焊材维持 40-60% 奥氏体/铁素体相比例，控制热输入 0.5-1.5 kJ/mm，层间温度 <= 150 C。"
    elif "CuNi 90/10" in (m_tube, m_base):
        filler = "ERCuNi"
        wps_note = "CuNi 90/10 白铜焊接：选用含钛脱氧 ERCuNi (70/30 Cu-Ni) 焊丝，高纯氩保护。"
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

    needs_ar_purge = (
        m_tube in ss_set
        or m_base in ss_set
        or m_tube in ni_set
        or m_base in ni_set
        or "TA2" in (m_tube, m_base)
        or "2205" in (m_tube, m_base)
        or filler == "ER309L"
    )
    if m_tube in al_set or m_base in al_set:
        shielding_gas = "Ar (99.995% AC-TIG) 12-18 L/min" if proc == "TIG" else "Nitrogen / Vacuum Brazing Atmosphere"
    elif "TA2" in (m_tube, m_base):
        shielding_gas = "Ar (99.999% + Trailing Shield) 15-22 L/min"
    else:
        shielding_gas = "Ar (99.99%) 10-15 L/min" if proc == "TIG" else "Fused/Agglomerated Flux (300-350 C x 2h bake)"
    back_purge = "Ar 5-8 L/min" if (proc == "TIG" and needs_ar_purge) else "N/A"
    current_a = "95-145 A (DCEN)" if proc == "TIG" else "320-460 A (DCEP)"
    voltage_v = "11-15 V" if proc == "TIG" else "28-32 V"

    if m_tube in cs_set or m_base in cs_set:
        preheat_c = "100-150 C (if thk >= 16mm)"
    elif m_tube == "Copper":
        preheat_c = "150-250 C"
    elif "TA2" in (m_tube, m_base) or m_tube in ni_set or m_base in ni_set or "2205" in (m_tube, m_base):
        preheat_c = "Ambient (>= 15 C; NO preheat)"
    else:
        preheat_c = "Ambient (>= 10 C)"

    if "Hastelloy C-276" in (m_tube, m_base) or "Inconel 625" in (m_tube, m_base):
        interpass_c = "<= 100 C"
    elif needs_ar_purge:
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
) -> Dict[str, Any]:
    """生成带边界/孔距碰撞校验、材质切削参数、NN+2-opt 路径优化与 Fanuc G83/G81 的 CNC 钻孔 .nc 程序。"""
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

    # 3. 材质转速/进给基准 (d_ref = 20 mm)
    mat_params = {
        "Copper": (1400.0, 160.0),
        "20#": (900.0, 110.0),
        "09CrCuSb": (900.0, 110.0),
        "304": (520.0, 65.0),
        "316L": (520.0, 65.0),
        "Al1060": (2200.0, 240.0),
        "Al1100": (2100.0, 230.0),
        "Al3003": (1950.0, 210.0),
        "TA2": (380.0, 50.0),
        "2205": (400.0, 52.0),
        "Hastelloy C-276": (260.0, 38.0),
        "Inconel 625": (240.0, 35.0),
        "CuNi 90/10": (1100.0, 130.0),
    }
    base_s, base_f = mat_params[mat]

    # 按孔径分组（升序），保证同类标准孔群一次装夹高效钻孔
    groups: Dict[float, List[Tuple[float, float]]] = {}
    for hx, hy, hd in norm_holes:
        dk = round(hd, 3)
        groups.setdefault(dk, []).append((hx, hy))

    z_safe = 25.0
    r_plane = 3.0
    z_depth = -(thk + 4.0)

    lines: List[str] = [
        "%",
        f"O{prog:04d} (OPENHX-STUDIO CNC DRILLING - MAT={mat} THK={thk:.1f}MM)",
        "G90 G21 G17 G40 G49 G80",
    ]

    total_unopt = 0.0
    total_opt = 0.0
    total_stroke_mm = 0.0
    total_feed_time_min = 0.0
    ordered_all: List[Dict[str, float]] = []
    tool_summaries: List[Dict[str, Any]] = []

    for t_idx, d_grp in enumerate(sorted(groups.keys()), start=1):
        pts = groups[d_grp]
        order, unopt_d, opt_d = _nn_2opt_path(pts)
        if not optimize_path:
            order = list(range(len(pts)))
            opt_d = unopt_d

        s_rpm = int(round(max(180.0, min(2800.0, base_s * (20.0 / d_grp)))))
        f_mm_min = int(round(max(35.0, min(320.0, base_f * math.sqrt(20.0 / d_grp)))))
        cycle_code = "G81" if thk <= 1.5 * d_grp else "G83"
        q_peck = round(min(6.0, max(2.0, 0.5 * d_grp)), 2)

        total_unopt += unopt_d
        total_opt += opt_d
        stroke_per_hole = (r_plane - z_depth)
        total_stroke_mm += len(pts) * stroke_per_hole
        total_feed_time_min += (len(pts) * stroke_per_hole) / f_mm_min

        lines.append(f"T{t_idx:02d} M06 (DRILL D={d_grp:.2f}MM)")
        lines.append("G54 G00 X0.000 Y0.000")
        lines.append(f"G43 Z{_fmt_nc(z_safe, 3)} H{t_idx:02d} M03 S{s_rpm} M08")

        first_pt = pts[order[0]]
        if cycle_code == "G83":
            lines.append(
                f"G98 G83 X{_fmt_nc(first_pt[0], 3)} Y{_fmt_nc(first_pt[1], 3)} "
                f"Z{_fmt_nc(z_depth, 3)} R{_fmt_nc(r_plane, 3)} Q{_fmt_nc(q_peck, 2)} F{f_mm_min}"
            )
        else:
            lines.append(
                f"G98 G81 X{_fmt_nc(first_pt[0], 3)} Y{_fmt_nc(first_pt[1], 3)} "
                f"Z{_fmt_nc(z_depth, 3)} R{_fmt_nc(r_plane, 3)} F{f_mm_min}"
            )
        ordered_all.append({"x": _norm_zero(first_pt[0]), "y": _norm_zero(first_pt[1]), "d": d_grp})

        for o_i in order[1:]:
            pt = pts[o_i]
            lines.append(f"X{_fmt_nc(pt[0], 3)} Y{_fmt_nc(pt[1], 3)}")
            ordered_all.append({"x": _norm_zero(pt[0]), "y": _norm_zero(pt[1]), "d": d_grp})

        lines.append("G80")
        lines.append(f"G00 Z{_fmt_nc(z_safe, 3)} M09")
        tool_summaries.append({
            "tool": f"T{t_idx:02d}",
            "hole_dia_mm": d_grp,
            "hole_count": len(pts),
            "cycle": cycle_code,
            "spindle_rpm": s_rpm,
            "feed_mm_min": f_mm_min,
            "peck_q_mm": q_peck if cycle_code == "G83" else 0.0,
        })

    lines.extend(["M05", "M30", "%"])
    saved_pct = round(((total_unopt - total_opt) / total_unopt) * 100.0, 2) if total_unopt > 1e-9 else 0.0
    rapid_time_min = total_opt / 10000.0
    dwell_retract_min = n_h * 0.025
    cycle_min = round(rapid_time_min + total_feed_time_min + dwell_retract_min, 2)

    return {
        "program_no": prog,
        "material": mat,
        "plate_thickness_mm": round(thk, 2),
        "hole_count": n_h,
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
    """解析并校验 Fanuc CNC 钻孔 .nc 程序语法、安全平面、固定循环闭环及孔坐标一致性。"""
    errors: List[str] = []
    if not gcode_text or not gcode_text.isascii():
        return {"valid": False, "errors": ["G-Code must be non-empty ASCII."], "holes_parsed": 0, "coords": []}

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

    in_cycle = False
    cycle_count = 0
    g80_count = 0
    coords: List[Tuple[float, float]] = []

    for ln in lines:
        code_part = re.sub(r"\(.*?\)", "", ln).strip()
        if not code_part:
            continue
        if "G83" in code_part or "G81" in code_part:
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
                coords.append((float(mx.group(1)), float(my.group(1))))

    if cycle_count == 0:
        errors.append("No G83/G81 drilling cycle found.")
    if g80_count < cycle_count:
        errors.append("Unclosed drilling cycle (missing G80 cancel).")

    if expected_holes is not None:
        if len(coords) != len(expected_holes):
            errors.append(f"Parsed hole count {len(coords)} != expected {len(expected_holes)}.")
        else:
            exp_pts = [(float(h.get("x", h.get("x_mm"))), float(h.get("y", h.get("y_mm")))) for h in expected_holes]
            unmatched = 0
            used = [False] * len(exp_pts)
            for cx, cy in coords:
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
        "holes_parsed": len(coords),
        "cycle_count": cycle_count,
        "coords": [{"x": c[0], "y": c[1]} for c in coords],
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
    has_duplex_or_ni = any(m in ("2205", "Hastelloy C-276", "Inconel 625") for m in (m_tube, m_shell))
    has_ti_or_cuni = any(m in ("TA2", "CuNi 90/10") for m in (m_tube, m_shell))
    inspection_claim = "按合同约定"

    if mode == "hydrostatic":
        test_p_mpa = round(max(0.05, p_mpa * 1.25), 3)
        if has_austenitic_ss:
            medium = "洁净工业水 (不锈钢设备 Cl- <= 25 mg/L)"
            chloride_limit = "Cl- <= 25 mg/L"
        elif has_duplex_or_ni:
            medium = "洁净工业水 (双相钢/镍基合金设备 Cl- <= 50 mg/L)"
            chloride_limit = "Cl- <= 50 mg/L"
        elif has_ti_or_cuni:
            medium = "洁净工业水 (钛/铜镍耐氯离子设备 Cl- <= 200 mg/L)"
            chloride_limit = "Cl- <= 200 mg/L"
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
