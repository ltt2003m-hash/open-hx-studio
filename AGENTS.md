# AGENTS.md — AI Coding Agent Guidelines for OpenHX-Studio

- **Dual-Kernel Parity**: Any change to physics equations, flange data, STEP B-Rep exporters, workshop CAM generators, or compliance rules in `src/open_hx/` MUST be mirrored in `web/js/*.mjs` so `tests/test_cross_lang_parity.py`, `tests/test_r1_physics_benchmarks.py`, and `tests/test_r2_step_workshop.py` pass within `<= 1e-6`.
- **Self-Hosted Web Policy**: Never add external CDN `<script>`, `<link>`, font, or analytics/form-POST URLs inside `web/`. All browser execution and RFQ exports must work 100% offline.
- **Local Stdio MCP Integration**: Use the built-in zero-dependency stdio JSON-RPC 2.0 MCP server (`open-hx mcp` or `open-hx-mcp`, module `open_hx.mcp_server`) rather than external hosted endpoints.
- **Engineering & Whitelist Guardrails (R4)**:
  - **Allowed Material Whitelist Only**: `Copper` (`TP2` / `紫铜`), `304`, `316L`, `20#` (`20#碳钢`), and `09CrCuSb` (`ND钢`). Reject all non-whitelist alloys (light alloys, titanium grades, duplex stainless, nickel-base alloys).
  - **Allowed Fin-Bonding Process Whitelist**: `tension_wound` (`缠绕`), `plate_collar` (`套片`), `g_embedded` (`镶嵌`), `integral_rolled` (`整体轧制`), `hf_welded` (`高频焊`), `brazed` (`钎焊`).
  - **Pressure & Scope Boundaries**: ASME Sec VIII Div.1 / GB/T 150 checks are engineering pre-estimates only (never replace statutory pressure-vessel design stamps). Preheaters strictly enforce `< 0.1 MPa` (`< 100 kPa`) design pressure and `< 100 kPa` gas/air pressure drop.
  - **Neutral Open-Source Hygiene**: Keep all source files, datasets, CAD headers, docs, and GitHub metadata 100% vendor-neutral and free of internal pricing heuristics.
