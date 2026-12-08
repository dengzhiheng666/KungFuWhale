# Data Studio

Data Studio is Kung Fu Whale's local analytics workspace for files, SQLite databases and
enterprise warehouses. It lives behind the database icon in the app's new activity rail and
keeps its work in the active working folder under `.kungfu-studio/`.

<p align="center">
  <img src="assets/studio-tour-en.gif" alt="Data Studio tour of all seven tabs on the insurance demo" width="900" />
  <br/>
  <sub>A 90-second tour of every tab on the <a href="#insurance-demo">insurance demo</a>.
  <a href="assets/studio-tour-en.mp4">MP4</a> · <a href="assets/studio-tour-zh.mp4">中文 MP4</a></sub>
</p>

## What is included

| Workspace | Capabilities |
| --- | --- |
| **SQL Editor** | Syntax-highlighted, schema-aware editor; run a statement or selection; history; CSV export; automatic visual; AI-generated, fixed and explained SQL. |
| **Data Manager** | A database-tool style browser for every source: expandable database/table/column tree, read-only row grid with sorting, type-aware per-column filters (contains, equals, comparisons, between, empty; match all/any; type-ahead distinct-value dropdowns), paging and CSV export, schema and key details, plus a cross-database relationship map with declared and inferred links. The map uses crow's-foot cardinality — one-to-one, one-to-many, many-to-one and many-to-many, with many-to-many bridges detected through junction tables. Any filtered view can be previewed as SQL and opened as a new saved query. |
| **Pivot Table** | Excel-style rows, columns, measures and filters; sum / average / count / distinct / min / max; heatmap, totals, number formats; AI configuration. |
| **Pivot Chart** | Twenty chart types — column, bar, stacked, 100% stacked, combo, line, area, waterfall, pie, donut, treemap, funnel, histogram, box plot, heatmap, scatter, bubble, radar, gauge and Sankey; linked to a pivot table or driven by its own query; crosshair tooltips, drag-to-zoom, click-to-hide legends, palettes, number formats, sorting, conditional formatting, PNG / SVG export. |
| **Dashboard** | Linked pivots, charts, KPI cards and notes on a customisable canvas: 12 / 16 / 24-column grid or freeform, eight-way resize, per-widget styling, undo/redo, width preview and presentation mode; AI layout; HTML / print-to-PDF export. |
| **Analysis** | Goal-driven report plans, section-by-section AI drafting, redraft prompts, Markdown editing, reusable/imported templates, attached pivots/charts/dashboards, Markdown / HTML / print export. |
| **Automation** | Natural-language schedule and runbook planning; refresh, **create new pivots/charts/dashboards/analyses**, CSV / HTML export and notification steps; run history; scheduled while the app is open. |

All seven workspaces share one source explorer and one copilot. Queries, pivots, charts,
dashboards, analyses and automations are saved together in `.kungfu-studio/studio.json`.

The workspace follows the app language (**EN / 中 toggle in the activity rail**). English is the
source language; `studio_i18n.js` and `studio_zh.js` provide the Simplified Chinese dictionary,
translated in place at render time. Asset, dataset and field names are never translated.

## Insurance demo

The **Demo** button in Data Studio (also available from the empty source list and command palette)
loads a temporary, self-contained insurance-sales workspace:

- a deterministic SQLite dataset with 1,440 rows covering 12 months, six product lines, five
  regions and four channels, plus a product-target table;
- four linked SQLite databases — sales, customer 360, distribution master and service operations —
  with 12 tables, 18 key links (13 across databases) and a product × channel junction table, so the
  Data Manager has a realistic map on first run. Declared foreign keys are drawn solid; links
  inferred from matching primary-key names are dashed; every edge carries a crow's-foot cardinality
  label (`1:1`, `1→N`, `N→1` or `N:M`), and the junction table adds one many-to-many bridge;
- seven saved queries for KPIs, product profitability, region/channel performance, retention,
  target gaps and channel efficiency;
- three pivots (product × month premium, loss ratio by region × channel, new vs renewal by
  channel), five charts, a four-KPI executive dashboard with a written summary, a six-section
  AI-assisted report and a monthly refresh/export/notify automation.

The demo workspace is held in memory: autosave is disabled, the banner stays visible, and
**Exit demo** restores the real workspace. Generated demo SQLite files live under
`.kungfu-studio/demo/` and can be deleted at any time; they are regenerated on the next demo
launch.

Open **Data Manager → Relationships** to explore the demo map, or **Browse** to read any table.
The guided tour opens this map automatically at step 8.

The cardinality bar above the map labels all four relationship shapes and shows how many links of
each kind exist. Every edge gets a crow's-foot cap at both ends (a bar for **one**, a three-pronged
foot for **many**) and a fixed-size `1:1`, `1→N`, `N→1` or `N:M` pill placed beside the curve. Use
the **swap** control to read the same links as one-to-many or many-to-one; select a table or a pill
to see the keys, unique-key evidence and — for an `N:M` bridge — the junction table and its two
join columns in the details panel.

<table>
  <tr>
    <td width="50%" align="center"><img src="assets/studio-sql-en.jpg" alt="SQL Editor"><br/><sub><b>SQL Editor</b></sub></td>
    <td width="50%" align="center"><img src="assets/studio-data-en.jpg" alt="Data Manager browsing a table"><br/><sub><b>Data Manager → Browse</b></sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/studio-relations-en.jpg" alt="Cross-database relationship map with cardinality"><br/><sub><b>Data Manager → Relationships</b></sub></td>
    <td align="center"><img src="assets/studio-pivot-en.jpg" alt="Pivot table with heatmap"><br/><sub><b>Pivot Table</b></sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/studio-chart-en.jpg" alt="Pivot chart as a treemap"><br/><sub><b>Pivot Chart</b></sub></td>
    <td align="center"><img src="assets/studio-dashboard-en.jpg" alt="Executive dashboard"><br/><sub><b>Dashboard</b></sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/studio-analysis-en.jpg" alt="AI-assisted analysis"><br/><sub><b>Analysis</b></sub></td>
    <td align="center"><img src="assets/studio-automation-en.jpg" alt="Automation runbook"><br/><sub><b>Automation</b></sub></td>
  </tr>
</table>

In **Browse**, use the funnel on a column header or the **Filter** button to build conditions.
The value field is a combobox: type any value, or open the chevron to search and pick from the
column's distinct values. Filters can be combined with **All** or **Any**, and the toolbar keeps
active conditions as removable chips. **SQL** turns the current filters, match mode, sort order
and optional paging into a `SELECT`; review or copy it, then open it as a new query without
overwriting the current one.

## Charts

Every chart surface — SQL **Visual**, **Pivot Chart**, **Dashboard** widgets and **Analysis**
exhibits — uses one SVG engine (`studio_charts.js`). Pick the type that matches the question:

| Goal | Chart types |
| --- | --- |
| Compare categories | Column, Bar, Stacked column, 100% stacked, Combo (first series as columns, the rest as lines on a second axis) |
| Trend over time | Line, Area, Waterfall (running total of increases and decreases, ending in a total) |
| Share of a whole | Pie, Donut, Treemap, Funnel |
| Distribution | Histogram, Box plot (median, quartiles, outliers per series), Heatmap (category × series) |
| Relationships | Scatter, Bubble (second series sets the size), Radar, Gauge (value against a target series or maximum), Sankey (categories flow to series) |

In every chart: hover for a crosshair tooltip with each series' value, **drag across** a column,
line, area, combo or waterfall chart to zoom (double-click or **Reset zoom** to undo), and click a
legend entry to hide or show a series. The Pivot Chart panel adds a palette, number format
(auto, number, compact, percent, currency), category sorting, smooth lines, a gauge maximum and
conditional formatting (threshold colours or an intensity gradient for single-series charts). Export
a chart as **SVG** or **PNG**; dashboard and analysis exports always render with the light theme.

## Dashboard canvas

A dashboard composes saved pivots, charts, KPI cards and Markdown notes; every card stays linked to
its source asset, so a pivot or chart edit updates every dashboard that uses it.

**Layout.** **Layout** switches the canvas into edit mode. Drag a card by its header to move it and
pull any edge or corner to resize it; moving or resizing onto another card pushes cards down, and
**Tidy** pulls them back up. **Auto arrange** reflows every card into reading order, **Fit** resets
the canvas to the full window width, and **Undo / Redo** (or `Ctrl/⌘ + Z`, `Ctrl/⌘ + Shift + Z`)
walk the layout history. With a card selected, arrow keys nudge it, `Shift + Arrow` resizes it,
`Delete` removes it, `Enter` opens its settings and `Ctrl/⌘ + D` duplicates it.

**Canvas settings** (gear in the dashboard toolbar) control the grid: 12, 16 or 24 columns; row
height, gap and padding; compact or freeform placement; card background (grid, dots, plain or glow),
accent colour, corner radius, shadows, card headers and a fluid or fixed content width. Comfortable,
Compact and Spacious presets set the density in one step.

**Widget settings** are available from the card menu or by double-clicking a card. Each card has a
title, subtitle, accent, fill, alignment, padding, corner radius, shadow and header visibility, plus
exact column/row/size fields and one-click Full width, Half, Third, Short, Tall and Reset sizes.
Type-specific controls add:

- **KPI** — measure field and aggregation, label and caption, number format (auto, number, compact,
  percent, currency), decimals, prefix/suffix and currency symbol, a comparison field/aggregate with
  percent or absolute delta, and an optional sparkline of any numeric field.
- **Chart** — chart type override (any of the 20 chart types), palette (Studio, Corporate,
  Tableau, Ocean, Sunset, Forest, Berry, Pastel, Mono), legend, data labels and stacking, on top of
  the chart's own configuration.
- **Pivot** — how many grouped rows to show before the "more groups" footer.
- **Note** — Markdown content, text size and alignment.

The toolbar width menu previews the dashboard at 1440, 1200, 1024, 768 or 420 px (narrow widths use
the stacked card layout); **Present** hides the app chrome and opens the canvas full screen, with
`Esc` to exit. **Export → HTML / Print / PDF** renders the saved canvas geometry, backgrounds,
accents and widget styles, so the exported file matches the on-screen dashboard.

## Connect data

1. Choose a working folder in Kung Fu Whale.
2. Click the database icon in the activity rail, then **Add data source**.
3. Pick a file or connector, review the schema, and start querying.

Out of the box:

- SQLite (`.db`, `.sqlite`, `.sqlite3`)
- CSV, TSV, delimited TXT
- JSON and JSONL
- XLSX (first worksheet, dependency-free reader)

Optional connector pack:

```powershell
pip install -r requirements-data.txt
```

| Connector | Driver | Extra system requirement |
| --- | --- | --- |
| SQL Server | `pyodbc` | Microsoft ODBC Driver 18 for SQL Server, 64-bit to match Python |
| Microsoft Access | `pyodbc` | Microsoft Access Database Engine, 64-bit |
| Oracle | `oracledb` | None for Thin mode |
| Trino | `trino` | None |
| PostgreSQL | `psycopg` | None |
| MySQL / MariaDB | `pymysql` | None |
| Parquet | `pyarrow` | None |

If a driver is absent, the studio detects it and shows the exact install guidance in the
source dialog.

Flat files are imported into an in-memory SQLite table. Imports stop at 200,000 rows and show a
warning when truncated; query results and the row grid are capped at 2,000 rows, while CSV
exports are paged up to 20,000 rows and say so when the limit is reached.

## AI and privacy

- Copilot calls use the same DeepSeek key configured in Kung Fu Whale Settings.
- The application sends only the source schema, a small row sample, aggregate context, the
  current SQL / pivot configuration and the user's prompt. It does not upload the full result set.
- Generated SQL is re-validated by the server's read-only guard before execution; the guard
  rejects comments, quoted literals and multi-statement tricks that could hide a write.
- Database passwords are kept in the browser's memory for the session and sent with each request;
  the server does not persist them. A password embedded in an Oracle "Advanced DSN" is redacted
  before the workspace is written to disk.
- Source data stays local. AI analysis content is written to `.kungfu-studio/studio.json` and
  exports are written to `.kungfu-studio/exports/`.

## Automation notes

Schedules are loaded when the app starts and run while the Kung Fu Whale window is open. If the
app was closed across a scheduled time, the missed run executes once when it reopens. Exports are
server-written to `.kungfu-studio/exports/`, so they are available even if the browser is closed.

A runbook can refresh existing assets, create a new pivot or chart from a dataset brief, create a
new dashboard from saved assets, create a new AI-drafted analysis, export data/analyses/dashboards
and send an in-app notification. AI create steps use the configured DeepSeek key and may produce
usage charges. Generated assets are saved into the workspace like any manually created asset.

## Keyboard shortcuts

| Shortcut | Action |
| --- | --- |
| `Ctrl / ⌘ + Enter` | Run SQL or send copilot prompt |
| `Ctrl / ⌘ + K` | Command palette |
| `Ctrl / ⌘ + S` | Save the studio |
| `Ctrl / ⌘ + Shift + D` | Toggle Data Studio |
| `Ctrl + Space` | SQL field autocomplete |
| `Esc` | Close a modal, menu or the studio |
