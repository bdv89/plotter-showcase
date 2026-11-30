# Changelog

All notable changes to Plotter. Versions follow [Semantic Versioning](https://semver.org/);
the version number lives in `web/backend/main.py` (`FastAPI(version=...)`) and
`web/frontend/package.json`. Each version deployed to production is a git tag `vX.Y.Z`.

## [Unreleased]

## [0.5.0] — 2026-11-30

### Added
- **Referents** (`GET`/`POST /api/referents`): self-declaration of who to contact for help on
  Plotter, modelled on `core/metrics.py` (same `METRICS_DB` SQLite, dedicated table). Consumed
  by panda_hub's Plotter info panel, not by the Plotter frontend itself.

### Changed
- In-app tutorial (last step) mentions **Share**.

### Fixed
- The MCP connection command (Help panel, README, DEPLOY.md) was missing the trailing slash
  FastMCP requires (`streamable_http_path="/"`, PITFALLS #8): without it, `POST /plotter/mcp`
  landed on the frontend's static-file mount instead of the MCP server and failed with 405,
  so copy-pasting the documented command never actually connected. Found while verifying the
  MCP server end-to-end (official `mcp` SDK client, local reproduction of the nginx + FastAPI
  mount order) on 2026-11-16.

## [0.4.0] — 2026-10-13

### Added
- **Share links**: the **Share** button freezes the session (data, figure, processing,
  extractions) into a snapshot and returns a link, valid 90 days. Opening it copies the snapshot
  into a session of the recipient's tab: their usual session in other tabs is untouched, and a
  reload keeps the copy (`api/share.py`, `ShareButton.tsx`, `utils/session.ts`). MCP tool
  `share`. Settings `SHARES_DIR`, `SHARE_RETENTION_DAYS`, `PUBLIC_URL`.
- Experimental metadata, step 3: vocabulary (`vocab/`), validator (`tools/validate_meta.py`),
  metadata files for the demo dataset (see `docs/METADATA.md`).

### Fixed
- Extracted values are stored under the name the user sees (custom name, X-interval suffix)
  instead of `<operation>(<column>)`. Before, Save/Load, page reloads (and now share links)
  showed the technical name, recipes no longer matched their column, and two extractions that
  differed only by their X interval overwrote each other on the server.

## [0.3.0] — 2026-10-06

First tagged release. It covers everything since the move from the desktop application to the
web application (0.2.0, June 2026).

### Added
- **Folder watch**: follow a folder of the shared drive. New files are loaded and plotted,
  files that grow are redrawn live (an incomplete last line is ignored), and extraction recipes
  are replayed on every change (`api/watch.py`, `FolderWatch.tsx`).
- **MCP server** at `/mcp`: an AI agent can list, open, describe, plot, extract, compute
  statistics and save, through the same code path as the UI.
- **Extract tab** with per-population statistics (n, mean, sample SD, CV %, min, max,
  median), legend colours, adjustable decimals, and replayable extraction recipes
  (**Re-extract**).
- **Statistics table inside the figure**, exported with SVG/PNG (off by default).
- **Drawing layer** on the plot (rectangles, lines, arrows, text), and high-resolution SVG and
  PNG export.
- **Metrics tab**: connection tracking (hits per endpoint, unique IPs, daily activity).
- Step-by-step **tutorial** (Tuto button), keyboard shortcuts, help panel.
- Data tab redesign: two-column layout, shared Group by / Palette / Legend controls.
- Showcase documentation, synthetic demo dataset, screenshots, benchmark script, third-party
  licence inventory; Apache-2.0 licence.

### Changed
- Processing is applied inline on the read path (`core/processing.py`); `/api/process` removed.
- Deployment: services are stopped before `pip install`, dependencies are always synced, and a
  post-build check rejects inconsistent frontend builds.

### Fixed
- Blank page in production (Plotly bundle import) and API 404 after a build without
  `VITE_API_URL`.
- Session lock freeze on concurrent requests.
- Plot title editable again without the ghost subtitle; header usable on mobile; long plots
  scroll.

### Known issues
See [TODO.md](TODO.md).

## [0.2.0] — 2026-06-21

Web application (FastAPI + React) replacing the PyQt5 desktop application, which is archived
under the tag `legacy-desktop-2026-06-21`.
