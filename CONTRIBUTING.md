# Contributing to OpenHX-Studio

Thank you for contributing to **OpenHX-Studio**!

## Development Workflow

1. Fork the repository and create a topic branch (`feat/...` or `fix/...`).
2. Keep Python (`src/open_hx/*.py`) and Browser ESM (`web/js/*.mjs`) strictly synchronized (`<= 1e-6` numerical parity).
3. Enforce the 5-material whitelist (`Copper`/`TP2`, `304`, `316L`, `20#`, `09CrCuSb`) and 6 verified fin-bonding processes across all solvers and UI presets (never introduce non-whitelist alloys).
4. Run the full verification suite before opening a PR:
   ```bash
   python -m pytest -v
   node --test tests/kernel.test.mjs
   ```
5. Ensure all exported CAD/CAM outputs pass deterministic validators:
   - `validate_r12_dxf` (`AC1009` with layer `"0"`)
   - `check_stl_watertight` (strict 2-manifold positive volume)
   - `validate_step_ap214` (ISO 10303-21 AP214 `CLOSED_SHELL` B-Rep)
   - `parse_and_validate_gcode` (Fanuc `G83`/`G81` + `G80` closure)
6. Keep `web/` 100% self-hosted with zero external runtime CDN requests and keep `web/assets/` non-video and `<= 35 MB`.

See [docs/GOOD_FIRST_ISSUES.md](docs/GOOD_FIRST_ISSUES.md) for starter engineering tasks.
