## Summary

- Describe the physics, CAD/STEP, workshop CAM, MCP/CLI, or Web Workbench change.

## Verification Checklist

- [ ] `python -m pytest -v` passes (core, R1 physics benchmarks, R2 STEP/workshop, `<= 1e-6` Python/ESM parity, Playwright E2E, and `test_repo_compliance.py`)
- [ ] `node --test tests/kernel.test.mjs` passes
- [ ] Web workbench makes zero external runtime CDN or network requests
- [ ] Material whitelist (`Copper`, `304`, `316L`, `20#`, `09CrCuSb`) and R4 zero-leak compliance verified
