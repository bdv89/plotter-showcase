# vocab/ — shared vocabulary for experiment metadata

Machine-readable side of [docs/METADATA.md](../docs/METADATA.md).

| File | Role |
|---|---|
| `meta.schema.json` | JSON Schema of `<experiment_id>_meta.json`: structure, mandatory fields, confidentiality levels. Schema 2 (PEOscillo) and schema 3 (this design). |
| `quantities.json` | Allowed `grandeur` keys, their labels (en/fr), compatible units, and the EMMO class once identified (`emmo`, `null` until then). |
| `units.json` | Allowed units as UCUM codes, with their QUDT IRI. |
| `plotter-context.jsonld` | JSON-LD context: maps metadata keys to reference terms (schema.org, QUDT). Used as the second context of exported RO-Crate packages. |

Check metadata files with `python tools/validate_meta.py <file or folder>…` (exit code 1 if
anything is wrong). The same checks run in Plotter (`web/backend/core/metadata.py`).

## Mapping status

| Kind of term | Reference | Status |
|---|---|---|
| Identifiers, dates, operator, instrument, keywords, licence, access level | schema.org | mapped |
| Units | UCUM codes → QUDT IRIs (`units.json`) | mapped |
| Quantities (`grandeur`): stress, thickness, potential… | EMMO quantity classes | **pending** (`emmo: null`) |
| Sample, process (PEO, electroless, electroplating) | EMMO / domain ontology | **pending** |
| Measurement methods | CHAMEO | **pending** |
| Everything else (`fiche`, `bain`, `consigne`, …) | local terms `urn:materianova:plotter:vocab:<key>` via `@vocab` | provisional |

## Rules

- **Never invent an IRI.** An EMMO or CHAMEO term is added only after it has been checked in the
  published ontology; until then `emmo` stays `null`.
- A new quantity or unit is added **here first**, then used in metadata files. The validator
  rejects unknown keys and units that do not match the quantity.
- Keys never change once used; labels may.
- The local namespace `urn:materianova:plotter:vocab:` is provisional: it will be replaced by a
  resolvable namespace (e.g. a w3id.org address) before packages leave Materia Nova.
