# OpenHX-Studio (Русский)

**Детерминированный теплотехнический расчёт теплообменников, точка росы кислот, база фланцев DN15–DN600 (ГОСТ/EN/ANSI/JIS/HG) и 3D Веб-станция**

[English](../../README.md) · [简体中文](README.zh-CN.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Русский](README.ru.md) · [日本語](README.ja.md)

<p align="center">
  <a href="https://ltt2003m-hash.github.io/open-hx-studio/">
    <img src="../../web/assets/demo/open_hx_studio_demo.gif" alt="OpenHX-Studio 3D Демо теплообменника и фланцев" width="720" />
  </a>
</p>

---

## Веб-станция 3D и быстрый запуск

- **Веб-верстак 3D**: [https://ltt2003m-hash.github.io/open-hx-studio/](https://ltt2003m-hash.github.io/open-hx-studio/) (полностью локальная сборка без внешних CDN, переключение `SI <-> IP`, экспорт DXF R12, герметичного STL, OpenSCAD и SVG A4)

```bash
pip install git+https://github.com/ltt2003m-hash/open-hx-studio.git && open-hx flange --od 215 --pcd 180 --bolts 8 --hole 18
```

## Основные возможности

- **Теплогидравлика**: LMTD (с поправкой Боумена $F$), $\varepsilon$-NTU, психрометрический расчёт влажного воздуха, насыщенный пар IAPWS-IF97, теплоотдача в трубах по Гнилинскому и со стороны воздуха по Бриггсу–Янгу / Робинсону–Бриггсу.
- **Кислотная точка росы**: Верхофф–Банчеро / Оккес / ЗареНежад ($H_2SO_4$) + Кианг ($HCl$), подбор `TP2 медь`, `SUS304`, `SUS316L`, `Сталь 20#`, `Сталь 09CrCuSb ND` (для атмосферного режима `< 0.1 МПа`).
- **Сверка фланцев DN15–DN600 по 5 стандартам**: Выявляет ключевые несовпадения, включая `ГОСТ 33259-2015 DN100 PN16 (OD 215 мм)` против `EN 1092-1 (OD 220 мм)` и `ANSI B16.5 (PCD 190.5 мм)`, с SVG-наложением коллизий и DXF `AC1009`.
- **Интеграция MCP**: Подключение через [`ltt2003m-hash/thermal-engineering-mcp`](https://github.com/ltt2003m-hash/thermal-engineering-mcp) (`https://mcp.wxjnhr.com/mcp`).

## Изготовление на заказ по замерам (без чертежей)

- **Производитель**: **MAZELU Heat Exchange** ([https://www.wxjnhr.com/en/](https://www.wxjnhr.com/en/)) · `sales@wxjnhr.com` · WhatsApp `+86 187 9561 3962`.
