# Contributing to OpenHX-Studio

Thank you for contributing to **OpenHX-Studio**!

## Development Workflow

1. Fork the repository and create a topic branch (`feat/...` or `fix/...`).
2. Keep Python (`src/open_hx/*.py`) and Browser ESM (`web/js/*.mjs`) strictly synchronized.
3. Run the full verification suite before opening a PR:
   ```bash
   python -m pytest -v
   node --test tests/kernel.test.mjs
   ```
4. Ensure all generated DXF outputs pass `validate_r12_dxf` (`AC1009`) and STL meshes remain 2-manifold watertight (`check_stl_watertight`).
5. Do not introduce external runtime CDN links into `web/`—all frontend assets must remain 100% self-hosted.

See [docs/GOOD_FIRST_ISSUES.md](docs/GOOD_FIRST_ISSUES.md) for starter engineering tasks.
