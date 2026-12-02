# Provenance: tracing a figure back to its data

Every saved pool (`.db`), share link and persisted session carries what is needed to answer: which
files, unchanged since when, processed how, by which software version, at whose request. It is
plain SQLite: no Plotter needed to read it. In the browser, the **Provenance** button shows it for the
current session ([example](AGENT_DEMO.md#checking-the-agents-work)).

| Question | Where in the pool |
|---|---|
| Which exact files? | `file_provenance`: SHA-256 and size of the bytes loaded, loading date |
| From which experiment? | `file_provenance.experiment` (JSON): content of the `<experiment_id>_meta.json` found next to the file |
| Which processing? | `pool_settings.processing_settings` for the figure; `extracted_columns.recipe` for each extracted value (columns, X interval, processing) |
| Which software, when? | `pool_settings.version`, `.session_started`, `.timestamp` (date of the save) |
| What did the AI agent do? | `action_log`: one row per MCP tool call — date, client, software version, tool, parameters, outcome |
| Is this the picture the agent saw? | `plot` rows of `action_log` contain the SHA-256 of the PNG returned |

```sql
SELECT at, client_name, client_version, tool, params, ok FROM action_log ORDER BY id;
SELECT f.filename, p.sha256, json_extract(p.experiment, '$.integrity')
FROM files f JOIN file_provenance p ON p.file_id = f.id;
```

## Experiment metadata

For files opened by an agent (`open_files`) or by the folder watch, Plotter looks in the same folder
for the metadata file that describes them (rule in [METADATA.md](METADATA.md) §2; PEOscillo writes
one per series). It keeps the experiment, sample and confidentiality level, the recorded checksum,
the analysis passes (algorithm version and parameters) and the edit history, plus the checksum of
the metadata file itself. `integrity` compares the recorded checksum with the file loaded:

- `match`: unchanged since it was recorded;
- `mismatch`: the file was modified. It is loaded anyway, and the agent is told;
- `not_declared`: the metadata file has no checksum for it.

A file uploaded from the browser has a checksum but no experiment: the server does not see its folder.

## Limits

- **The client name is declared, not verified**: it is what the MCP client announces at connection.
  There is no authentication on the MCP endpoint.
- **The journal is a record, not a seal**: whoever can write the pool file can edit it.
- It covers MCP calls only, not clicks in the browser.
- A `save` or `share` is not in the snapshot it produces; it is in the following ones. Opening a
  pool replaces the session, so the journal continues from the one of that pool.
- Answers are cut at 2,000 characters in the journal; parameters are complete.
- A pool carries the edit history of the experiment, **including user names**. Check it before
  sending a pool outside the lab.

## Compatibility

Version 0.6.0 only adds tables and columns. Older pools open as before; their original files are
unknown, so no checksum is made up for them. Plotter 0.5 opens the new pools and ignores the additions.
