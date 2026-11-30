# TODO

## Next (by priority, after v0.4.0)

1. **Fix the known issues below**, starting with the axis tick labels after rapid style edits:
   it is the most visible to users and can affect an exported figure.
2. **Scientific validation tests + CI**: test computed results against independent references
   (statistics vs NumPy/SciPy, extractions on analytic signals, CSV/European/units/BOM parsing),
   using the synthetic dataset; GitHub Actions running pytest, Vitest, ruff, ESLint and the
   build, with a badge in the README.
3. **Real-usage figures** from the production Metrics tab (period, active days, unique users,
   requests, files processed) to back "in production for months" in the README and the proposal.
4. **Remove the stale `.jj` folder** in the prod folder (`…\260324`): out of sync since the
   2026-10-06 history rewrite (backed up), unless Jujutsu is still used.
5. **In-app tutorial screenshots** (`web/frontend/public/tutorial/`) still show real tribology
   tests (`Essai_70…`) and are public through the showcase: redo them with the synthetic
   dataset and adapt the tutorial text, if real data must not be shown.

## Experimental metadata (resume here)

Design: [docs/METADATA.md](docs/METADATA.md) (schema v0, four confidentiality levels, RO-Crate
exchange format, EMMO plan). Vocabulary rules: [vocab/README.md](vocab/README.md).

- [x] **Step 3 — vocabulary and validator**: `vocab/` (JSON Schema, JSON-LD context, quantities,
  units), `web/backend/core/metadata.py`, `tools/validate_meta.py`, one `_meta.json` per demo file
  in `examples/demo-data/`, `tests/test_metadata.py`, `.gitattributes` keeping checksummed data
  byte-exact.
- [ ] **Step 1 — process experts**: define the electroless Ni-P and electroplating blocks
  (`docs/METADATA.md` §3.2 lists candidate fields) and the sample ID convention
  (proposal: `<project code>-<number>`).
- [ ] **Step 2 — PEOscillo** (other repository, dedicated session): write `schema: 3`
  (`fiche.projet`, `fiche.procede`, `fiche.instrument`, `confidentialite`, `donnees` built from
  `acquisition.voies`); add `.gitattributes` `-text` if series are ever stored in git.
- [ ] **Step 4 — Plotter reads metadata**: on Load and Watch, find the `_meta.json`
  (`metadata.find_for`), show it in the Data tab with missing mandatory fields
  (`metadata.issues`), store it in the `.db`, and allow **Group by a metadata field**
  (e.g. `fiche.bain.pH`) instead of file-name tokens. Warn or block when sharing a
  `confidential` dataset.
- [ ] **Step 5 — RO-Crate export** of a session, with the confidentiality rules
  (`metadata.most_restrictive`).
- [ ] **Step 6 — EMMO / CHAMEO terms** in `vocab/quantities.json` (`emmo` field) and a
  surface-treatment domain ontology if none exists: needs an ontology partner.
- [ ] **To decide**: licence of the demo data (declared CC-BY-4.0).

## Known issues

- **Axis tick labels after rapid style edits**: when several figure settings change in quick
  succession (e.g. typing a title), Plotly can fall back to its default axis range (−1…6) for
  the tick labels while the curves stay correct. The labels come back as soon as the traces are
  recomputed (any data change). To fix in `PlotView.tsx`.
- **Axis unit suffix overlaps the axis title**: the *Unit* field adds a suffix to every tick
  label, but the plot margin does not account for its width. Workaround: put the unit in the
  axis title, e.g. `Internal stress (MPa)`.
- **Statistics table inside the figure**: the two-level header is misaligned and the last row
  can be clipped at the bottom of the figure. The statistics shown in the Extract tab are
  correct.

## Done
- [x] **Share links** (after v0.3.0) — snapshot + link, per-tab session for the recipient,
  90-day retention, MCP `share` tool; fixed the loss of custom extraction names on the way
  (see CHANGELOG). Released in v0.4.0 (2026-10-13).
- [x] **Statistics table OFF by default** (Plot tab) — `DEFAULT_STATS.visible = false` in
  `appStore.ts`: it is a figure ornament and must not appear on the plot as soon as a value is
  extracted. The On/Off chip in `StatsBar` turns it on; a pool keeps its own setting.
- [x] **Legend colour in the Extract tab** — a `.legend-dot` marker at the start of each row in
  both Values **and** Populations, to link a row of numbers to a curve. A population only shows
  its marker if all its members share the same colour (without "Group by", the checked files
  form a single multicoloured population). Frontend only, deployed to production on 2026-08-19.
- [x] **Metrics tab** — connection tracking (IPs + hits per endpoint + daily activity), modelled
  on picture_to_CAS. Backend: middleware + `core/metrics.py` + `api/metrics.py` (SQLite
  `METRICS_DB`). Frontend: `MetricsView.tsx`. This one-time deploy (2026-08) needed a
  `Restart-Service CSVPlotter` (admin) to load the new backend code — already done, not a
  standing task. A live `/api/metrics/summary` 502 today is a separate, current outage.
