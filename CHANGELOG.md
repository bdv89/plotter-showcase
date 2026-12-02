# Changelog

All notable changes to Plotter. Versions follow [Semantic Versioning](https://semver.org/);
the version number lives in `web/backend/version.py` and
`web/frontend/package.json`. Each version deployed to production is a git tag `vX.Y.Z`.

## [Unreleased]

## [0.7.0] — 2026-12-02

### Added
- **Provenance** button: source files with their checksum, experiment and integrity, and the journal
  of the AI agent, for the current session (`GET /api/provenance`, read-only).
- **Recorded demo of an AI agent** ([docs/AGENT_DEMO.md](docs/AGENT_DEMO.md)), from a chemical inventory
  to a shared analysis, on synthetic PEO runs and a fictitious stock (`examples/peo-agent-demo/`).
- Vocabulary: electric power (`puissance`, W).

### Fixed
- The **Integral** extraction always failed ("Extraction returned no result") with the pinned NumPy,
  which no longer has `np.trapz`.

## [0.6.0] — 2026-12-02

### Added
- **Provenance in every pool** ([docs/PROVENANCE.md](docs/PROVENANCE.md)): SHA-256 of each source
  file, session start and save dates, recipe of each extracted value, and the journal of what an AI
  agent did through MCP (client declared at the handshake, tool, parameters, outcome, checksum of
  the figure returned). Tables `file_provenance` and `action_log`; older pools still open, and
  Plotter 0.5 opens the new ones.
- Experiment metadata (`<experiment_id>_meta.json`, e.g. from PEOscillo) found next to a file opened
  by an agent or by the folder watch is carried into the pool: recorded checksum, algorithm versions,
  edit history. A data file modified since the experiment is reported (`integrity: mismatch`).

### Fixed
- A pool saved by an agent reopened with **raw** curves even when the agent had plotted processed
  ones: `plot` did not record its processing.
- The pool version was always `web-0.1.0`, its date was empty, and the operation of an extracted
  value was saved as `Unknown`.

### Changed
- The version number has a single source in the backend, `web/backend/version.py`.
- `tools/publish-showcase.ps1` publishes one commit per release instead of the private history, and
  also refuses the name of the machine and of the user running it.

## [0.5.2] — 2026-11-30

### Fixed
- Nom d'hôte interne écrit en clair par erreur dans le CHANGELOG, `mcp_server.py` et la doc
  (entrée v0.5.1) — reformulé en générique avant publication de la vitrine publique.

## [0.5.1] — 2026-11-30

### Fixed
- MCP inaccessible derrière nginx (`421 Misdirected Request`) : FastMCP active par défaut une
  protection anti-DNS-rebinding qui n'autorise que `Host: 127.0.0.1*`/`localhost*` (déclenchée
  dès que le serveur écoute sur `127.0.0.1`, ce qui est le cas par défaut). Derrière le reverse
  proxy, le `Host` transmis est celui du serveur (son nom LAN) → rejeté avant même d'atteindre
  le code applicatif, qui lui fonctionnait déjà. Désactivée explicitement dans `mcp_server.py`
  (déjà hors du modèle de confiance LAN documenté — pas d'authentification). Trouvé en vérifiant
  le MCP de bout en bout via le vrai chemin externe (`http://<serveur>/plotter/mcp/`), après avoir
  aussi découvert et corrigé l'absence du bloc nginx `/plotter/mcp` lui-même (jamais ajouté à
  `services.conf` depuis l'introduction du MCP en v0.3.0 — donc jamais joignable en externe avant
  ce jour, quel que soit le slash final).
- Bloc nginx `/plotter/mcp` et `/plotter-exp/mcp` : n'existaient pas dans la config nginx réelle
  (`services.conf`), malgré le modèle fourni dans `services-plotter*.conf`. Ajoutés avec un pattern
  à deux blocs (`location =` exact + `location` préfixe avec slash, tous deux vers
  `http://127.0.0.1:<port>/mcp/`) qui tolère la commande de connexion avec ou sans slash final —
  calqué sur le pattern déjà utilisé par les services `inventory`/`inventaire` du lab.

## [0.5.0] — 2026-11-30

### Added
- **Referents** (`GET`/`POST /api/referents`): self-declaration of who to contact for help on
  Plotter, modelled on `core/metrics.py` (same `METRICS_DB` SQLite, dedicated table). Consumed
  by the lab portal's Plotter info panel, not by the Plotter frontend itself.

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
