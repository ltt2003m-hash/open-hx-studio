## Summary

- Describe the physics, CAD, or UI change.

## Verification Checklist

- [ ] `python -m pytest -v` passes (including `tests/test_cross_lang_parity.py` `<= 1e-6`)
- [ ] `node --test tests/kernel.test.mjs` passes
- [ ] Web workbench has zero external runtime CDN requests
- [ ] Full brand name `MAZELU Heat Exchange` used consistently in English copy
