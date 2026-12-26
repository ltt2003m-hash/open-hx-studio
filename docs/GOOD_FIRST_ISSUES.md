# Good First Issues & Roadmap

1. **Additional Fluid Property Tables**: Add propylene glycol and synthetic thermal-oil temperature-dependent property tables in both `src/open_hx/thermo.py` and `web/js/hx_kernel.mjs` with `<= 1e-6` cross-language parity tests.
2. **Inline vs. Staggered Finned Tube-Bank Mode**: Add inline tube-bank convective & pressure-drop correlations alongside the staggered triangular layout in `thermo.py` and `hx_kernel.mjs`.
3. **PN40 / Class 600 Flange Extension**: Extend `src/open_hx/data/flanges_dn15_dn600_5std.json` and `web/js/flange_data.mjs` with higher pressure-class flange geometry and verify AP214 STEP bolt-hole generation across every new record.
4. **Spiral-Plate Analytical STEP Export**: Port eccentric alternating-center half-cylinder spiral wall B-Rep generation into `step_export.py` and `step_export.mjs` with full Euler–Poincaré validation.
5. **DXF Layer Color Theme Presets**: Add dark/light CAD palette options in `cad_export.py` and `cad_export.mjs` while maintaining strict `AC1009` R12 validity.
