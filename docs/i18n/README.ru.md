# OpenHX-Studio (Русский)

**Детерминированный теплотехнический расчёт теплообменников, Bell-Delaware и TEMA FIV, ISO 10303-21 AP214 STEP B-Rep, цеховой CAM-пакет и 3D Веб-станция**

[English](../../README.md) · [简体中文](README.zh-CN.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Русский](README.ru.md) · [日本語](README.ja.md)

[Physics Whitepaper (EN)](../WHITEPAPER_EN.md) · [Case Studies](../CASE_STUDIES.md) · [Architecture](../ARCHITECTURE.md)

<p align="center">
  <a href="https://ltt2003m-hash.github.io/open-hx-studio/">
    <img src="../assets/workbench_procurement.png" alt="OpenHX-Studio 3D Веб-верстак и STEP AP214" width="760" />
  </a>
</p>

---

## Веб-станция 3D и быстрый запуск

- **Веб-верстак 3D (без внешних CDN)**: [https://ltt2003m-hash.github.io/open-hx-studio/](https://ltt2003m-hash.github.io/open-hx-studio/) (3 режима работы: Закупки, НИОКР-анализ и Цех CAM; переключение `SI ↔ IP`; экспорт AP214 `.step`, DXF R12 `AC1009`, герметичного `.stl`, `.scad`, `.svg` и ЧПУ-программ `.nc`)

```bash
pip install git+https://github.com/ltt2003m-hash/open-hx-studio.git
open-hx flange --od 215 --pcd 180 --bolts 8 --hole 18
open-hx export-step --target flange --dn 100 --standard GOST --out gost_dn100.step
```

## Основные возможности

- **Теплогидравлика и вибрация**: LMTD (поправка Боумена $F$), $\varepsilon$-NTU, влажный воздух (Buck 1981), пар IAPWS-IF97, Гнилинский + Хааланд/Колбрук, Бриггс–Янг / Грей–Уэбб, межтрубное пространство по **Bell-Delaware** ($J_c, J_l, J_b, J_s, J_r$), вибрация труб по **TEMA / Connors** (включая оконный пролёт $2 L_{bc}$) и предварительный расчёт тонкой стенки по **ASME Sec VIII Div.1 / GB/T 150** (только инженерная оценка; жёсткий предел `< 0.1 МПа` и `< 100 кПа` для воздухоподогревателей).
- **Кислотная точка росы и белый список сплавов**: Верхофф–Банчеро / Оккес / ЗареНежад ($\text{H}_2\text{SO}_4$) + Кианг ($\text{HCl}$) строго для `Copper (TP2)`, `304`, `316L`, `20#` и `09CrCuSb (Сталь ND)`.
- **Фланцы DN15–DN600 по 5 стандартам и цеховой CAM**: Сверка `ГОСТ 33259-2015 DN100 (OD 215 мм)` с `EN 1092-1`, `ANSI B16.5`, `JIS B2220` и `HG/T 20592`, раскрой 6-метровых труб 1D, карты сварки `ER309L` и генерация G-кода Fanuc `G83`/`G81` (оптимизация NN+2-opt).
- **Паритет Python ↔ Browser ESM (`<= 1e-6`) и локальный MCP**: `open-hx mcp` (stdio JSON-RPC 2.0 без внешних зависимостей).
