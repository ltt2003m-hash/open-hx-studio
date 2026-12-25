# AGENTS.md — AI Coding Agent Guidelines for OpenHX-Studio

- **Dual-Kernel Parity**: Any change to physics equations, flange data, or CAD exporters in `src/open_hx/` MUST be mirrored in `web/js/hx_kernel.mjs` or `web/js/cad_export.mjs` so `tests/test_cross_lang_parity.py` passes within `<= 1e-6`.
- **Self-Hosted Web Policy**: Never add external CDN `<script>`, `<link>`, or font URLs inside `web/`.
- **MCP Integration**: Reuse `ltt2003m-hash/thermal-engineering-mcp` (`https://mcp.wxjnhr.com/mcp`) rather than creating a duplicate MCP server in this repository.
- **Engineering & Brand Guardrails**:
  - English brand name is always `MAZELU Heat Exchange` (never omit `Heat Exchange`).
  - Whitelist materials only: `TP2 copper`, `SUS304`, `SUS316L`, `20# carbon steel`, `09CrCuSb ND steel` (+ `Aluminum` fin).
  - Non-pressurized / atmospheric `< 0.1 MPa` scope (EU/UK `PS <= 0.5 bar` or `<= DN25` SEP). Statutory fired-boiler pressure parts and uncertified pressurized duties are excluded.
