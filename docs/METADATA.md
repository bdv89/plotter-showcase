# Experimental metadata — schema v0 (draft)

**Status**: draft for discussion with the surface-treatment team. The vocabulary, the JSON Schema,
the validator and example files exist (step 3 of the [Implementation plan](#implementation-plan)).
Plotter reads the metadata file next to the data to record provenance ([PROVENANCE.md](PROVENANCE.md));
it does not display it yet.

**Goal**: every experiment carries its context (sample, process, instrument, operator,
confidentiality, provenance) in a file that sits next to the data in the project folders. The
context can be exchanged as a standard package that another lab can read without Plotter.
The design aims at the FAIR principles and leaves room for alignment with **EMMO**, the
European materials ontology, without being blocked by it.

**Scope of this version**: internal use and a standard **exchange format**. Persistent public
identifiers (DOI), a data repository and the full EMMO mapping come later (see
[Roadmap](#roadmap)).

---

## 1. Principles

1. **A metadata file next to the data**: `<experiment_id>_meta.json` in the same folder as the
   data files, in the existing project folders. No database or electronic lab notebook is
   required, and the metadata is copied, synchronised and archived together with the data.
2. **Built on PEOscillo's existing format.** PEOscillo already writes this file (schema 2) for
   every PEO series. Schema v0 **extends it without removing anything**: a PEOscillo file
   stays valid, and other instruments or tools produce the same structure.
3. **A common core plus a process block.** Some fields apply to every experiment; the bath and
   set-point fields depend on the process (PEO, electroless, electroplating…).
4. **Explicit confidentiality** on every dataset, with four predefined levels (§4).
5. **Meaning lives in a separate mapping file.** The keys stay simple and stable (PEOscillo's
   French keys are kept). A JSON-LD context maps each key to a reference term, so that adopting
   EMMO, or changing the mapping, never touches the data or the code (§6).

---

## 2. File and identifiers

| Item | Convention | Origin |
|---|---|---|
| Metadata file | `<experiment_id>_meta.json`, UTF-8, next to the data | PEOscillo |
| Experiment ID | `<prefix>_<YYYY-MM-DD>_<NN>`, e.g. `NIP_2026-10-09_03`; human-readable, unique per prefix and day, **never reused** | PEOscillo (`next_id`) |
| Global ID | `uuid`: 32 hex characters, generated once. Unique across labs; it can later be bound to a persistent identifier (DOI, handle). | PEOscillo |
| Sample ID | `fiche.echantillon.id`, **mandatory**. Convention to agree on: `<project code>-<number>`, e.g. `CRISTAL-0042` | to define |
| Data files | Any name. They are listed in `empreintes` (SHA-256) when the experiment ends. | PEOscillo |
| Schema version | `"schema": 3` for files following this document (PEOscillo writes 2) | new |

**Which metadata file describes a data file**: the `_meta.json` of the same folder that lists the
file name in `donnees` or `empreintes`; failing that, the one whose `experiment_id` prefixes the
file name (PEOscillo names its files `<experiment_id>_…`). Data file names therefore need not
follow any convention.

**Checksums and git**: raw data files are checksummed, so their bytes must never change. A
repository that stores such files must stop git from rewriting their line endings
(`.gitattributes`: `<folder>/** -text`); this is done for `examples/demo-data/`.

Writing rules (taken from PEOscillo): the file is written **atomically** (temporary file, then
rename); an existing file is never overwritten by a new experiment; every change to the *fiche*
is logged in `historique` (date, user, field, before, after).

---

## 3. Structure

`(P)` = already written by PEOscillo · `(new)` = added by schema v0 · **bold** = mandatory.

### 3.1 Core (every experiment)

| Key | Content | |
|---|---|---|
| **`experiment_id`**, **`uuid`** | §2 | (P) |
| **`schema`** | `3` | (P, value updated) |
| `station`, `utilisateur_windows` | Computer and account that created the file | (P) |
| `dates.debut`, `dates.fin` | ISO 8601 with time zone | (P) |
| **`fiche.operateur`** | Operator | (P) |
| **`fiche.objectif`** | Purpose of the experiment | (P) |
| **`fiche.echantillon.id`** | Sample ID (§2) | (P) |
| `fiche.echantillon.materiau`, `.surface_cm2`, `.preparation` | Substrate, treated area (cm²), surface preparation | (P) |
| **`fiche.projet`** | Project code (= project folder) | (new) |
| `fiche.procede` | `PEO`, `electroless`, `electroplating`, … — selects the process block (§3.2) | (new) |
| `fiche.instrument` | `{ "modele", "numero_serie", "logiciel", "version" }` | (new) |
| `fiche.tags`, `fiche.notes` | Free | (P) |
| **`confidentialite`** | §4 | (new) |

### 3.2 Process block

**PEO** (fields already in PEOscillo's *fiche*):

| Key | Content |
|---|---|
| `fiche.bain.composition`, `.concentration`, `.temperature_C`, `.pH`, `.reference` | Bath: composition, concentration, temperature (°C), pH, reference and age |
| `fiche.consigne.mode`, `.valeur`, `.unite` | Controlled quantity, set-point and its unit |
| `fiche.consigne.frequence_Hz`, `.rapport_cyclique`, `.polarite`, `.duree_prevue` | Pulse frequency (Hz), duty cycle, polarity, planned duration |

**Electroless Ni-P, electroplating**: **to be defined with the process experts.** The
`fiche.bain.*` fields are reused. Candidates for electroless Ni-P: bath loading (dm²/L),
deposition time, bath turnover (MTO), stirring, phosphorus content of the deposit, stress
measurement method. Candidates for electroplating: current density, deposition time, anode,
stirring.

### 3.3 Data description (new)

For each data file, each column is described **once**: no more units hidden in column headers
and no more conditions encoded in file names.

```json
"donnees": {
  "NiP_pH4.5_r1.csv": {
    "format": "text/csv",
    "separateur": ";",
    "decimale": ",",
    "colonnes": {
      "Time (min)":     { "grandeur": "temps",              "unite": "min" },
      "Thickness (µm)": { "grandeur": "epaisseur_depot",    "unite": "um" },
      "Stress (MPa)":   { "grandeur": "contrainte_interne", "unite": "MPa" }
    }
  }
}
```

- `unite` uses **UCUM** codes (`MPa`, `min`, `um`, `Cel`, `Hz`, `cm2`, `V`, `A`, `%`). UCUM is
  unambiguous and widely supported; the mapping file (§6) links each code to its QUDT unit IRI.
- `grandeur` is a key of the shared vocabulary (§6), not free text.
- PEOscillo already knows each channel's name, unit and conversion factor
  (`acquisition.voies`); it can fill `donnees` automatically.

### 3.4 Provenance

| Key | Content | |
|---|---|---|
| `empreintes` | `{ file: sha256 }` of the raw files at the end of the experiment | (P) |
| `empreintes_info` | Date and whether the checksums were computed afterwards | (P) |
| `acquisition` | Channels and real instrument settings | (P) |
| `captures` | One entry per capture (time-lapse series) | (P) |
| `analyses` | Each analysis run: date, user, algorithm version (hash of the source), parameters | (P) |
| `resultats` | Results declared after the experiment | (P) |
| `pieces_jointes` | Attachments with their SHA-256 | (P) |
| `historique` | Log of every change to the *fiche* | (P) |
| `traitements` | Plotter: software version, processing applied (method and parameters), extraction recipes → values. Written in the **export** (§5), not in the raw-data file. | (new) |

---

## 4. Confidentiality

```json
"confidentialite": {
  "niveau": "internal",
  "client": null,
  "fin_embargo": null,
  "licence": null
}
```

| Level | Who may receive the data | Typical case |
|---|---|---|
| `public` | Anyone; published with a licence (e.g. CC BY 4.0) | Results of a publication, showcase data |
| `consortium` | Partners of a named project, under its consortium agreement | RAISE or Interreg project data |
| `internal` | Materia Nova staff only | **Default** when the field is missing |
| `confidential` | Named people only, for a client (`client` mandatory) | Industrial contract work |

Rules:
- **No level means `internal`.** A file is never more open than what was explicitly declared.
- A package made of several experiments takes the **most restrictive** level of its members.
- `fin_embargo` (ISO date) records when a level is meant to be relaxed; it is never applied
  automatically.
- Exporting a `confidential` package outside Materia Nova will be refused by the tools, on the
  model of the leak check that guards the public showcase (`tools/publish-showcase.ps1`).
- FAIR does not mean open: a `confidential` dataset can still have findable, well-described
  metadata.

---

## 5. Exchange format: RO-Crate

The exchange package is an **[RO-Crate](https://www.researchobject.org/ro-crate/)**: a folder
(or zip) holding the data files and one `ro-crate-metadata.json` (JSON-LD, schema.org
vocabulary). RO-Crate is widely used in European research infrastructures and can be read by any
JSON tool, without Plotter. Plotter's working format stays the `.db` session; RO-Crate is what
leaves Plotter.

Content of a package exported from a Plotter session:

```
NiP-pH-study_2026-10-09/
├── ro-crate-metadata.json        # description of everything below
├── data/                         # raw files, unchanged (checksums verified)
│   ├── NiP_pH4.5_r1.csv  …
├── metadata/                     # the <experiment_id>_meta.json files, unchanged
├── results/
│   ├── extracted_values.csv      # one row per file, one column per extraction
│   └── populations.csv           # n, mean, SD… per population
└── figures/                      # exported SVG/PNG (optional)
```

Excerpt of `ro-crate-metadata.json` (RO-Crate 1.1):

```json
{
  "@context": [
    "https://w3id.org/ro/crate/1.1/context",
    "vocab/plotter-context.jsonld"
  ],
  "@graph": [
    { "@id": "ro-crate-metadata.json", "@type": "CreativeWork",
      "conformsTo": { "@id": "https://w3id.org/ro/crate/1.1" },
      "about": { "@id": "./" } },

    { "@id": "./", "@type": "Dataset",
      "name": "Internal stress of electroless Ni-P vs bath pH",
      "description": "Synthetic demo data — 3 bath pH values × 3 replicates.",
      "datePublished": "2026-10-09",
      "conditionsOfAccess": "internal",
      "hasPart": [ { "@id": "data/NiP_pH4.5_r1.csv" }, { "@id": "results/populations.csv" } ],
      "variableMeasured": [ { "@id": "#contrainte_interne" } ] },

    { "@id": "data/NiP_pH4.5_r1.csv", "@type": "File",
      "encodingFormat": "text/csv",
      "sha256": "…",
      "about": { "@id": "#NIP_2026-10-09_01" } },

    { "@id": "#contrainte_interne", "@type": "PropertyValue",
      "name": "Internal stress", "unitText": "MPa",
      "unitCode": "http://qudt.org/vocab/unit/MegaPA" },

    { "@id": "#plotter-extraction", "@type": "CreateAction",
      "instrument": { "@id": "#plotter-0.3.0" },
      "object": [ { "@id": "data/NiP_pH4.5_r1.csv" } ],
      "result": { "@id": "results/extracted_values.csv" },
      "description": "Final stress = Y at max(X) of 'Stress (MPa)'; no processing." },

    { "@id": "#plotter-0.3.0", "@type": "SoftwareApplication",
      "name": "Plotter", "version": "0.3.0" }
  ]
}
```

- `sha256` is not a schema.org term: it is declared in `vocab/plotter-context.jsonld`, the second
  context of the package.
- `CreateAction` + `SoftwareApplication` are RO-Crate's standard way to record **how a result was
  produced** (here: the extraction recipe and the processing settings).
- `variableMeasured` / `PropertyValue` (schema.org) carry the quantity and its unit. The EMMO
  term will be added in `propertyID` once agreed (§6).
- A column-level description (W3C **CSVW**) can be added later if partners need it; v0 stays with
  schema.org to keep a single vocabulary.

---

## 6. Vocabulary and EMMO alignment

The keys of the metadata file are mapped to reference terms in **one file**,
[`vocab/plotter-context.jsonld`](../vocab/plotter-context.jsonld). Allowed quantities and units
are listed in [`vocab/quantities.json`](../vocab/quantities.json) and
[`vocab/units.json`](../vocab/units.json); see [`vocab/README.md`](../vocab/README.md). Each entry records its reference term and how
certain the mapping is.

| Key | Reference term | Status |
|---|---|---|
| `experiment_id`, `uuid` | `schema:identifier` | sure |
| `dates.debut`, `dates.fin` | `schema:startTime`, `schema:endTime` | sure |
| `fiche.operateur` | `schema:agent` (a `schema:Person`) | sure |
| `fiche.instrument` | `schema:instrument` | sure |
| units (`MPa`, `min`, `um`, `Cel`…) | QUDT units, e.g. `unit:MegaPA`, `unit:MIN`, `unit:MicroM`, `unit:DEG_C` | sure |
| `empreintes`, `analyses` | PROV / RO-Crate provenance (`CreateAction`) | sure |
| `contrainte_interne`, `epaisseur_depot`, bath temperature, pH, … | **EMMO** quantity classes | **to be identified** |
| sample, process (PEO, electroless deposition…) | **EMMO** / domain ontology classes | **to be identified** |
| measurement methods (OCV, CV, stress measurement, tribology) | **CHAMEO** (EMMO characterisation ontology) | **to be identified** |

What "EMMO-aligned" means here, plainly:
- It is not a certification. Each domain term must be an EMMO class, or a subclass declared in a
  domain ontology that imports EMMO.
- Characterisation methods are probably covered by CHAMEO, and electrochemistry by EMMO's
  electrochemistry domain ontology. **We do not know of an EMMO domain ontology for surface
  treatment** (PEO, electroless, electroplating); this must be checked. If none exists, building
  one is a natural deliverable of a project such as RAISE, with an ontology partner.
- Until then, the mapping file contains only the terms we are sure of, and marks the others as
  pending. Adding an EMMO term later changes **only this file**.

---

## 7. Validation

- A **JSON Schema** ([`vocab/meta.schema.json`](../vocab/meta.schema.json)) checks structure,
  mandatory fields and confidentiality levels; `web/backend/core/metadata.py` adds the vocabulary
  checks (known quantity, known unit, unit compatible with the quantity). PEOscillo already marks
  missing mandatory fields in red; the same rules apply everywhere.
- Command line: `python tools/validate_meta.py <folder or files>` prints each problem and the
  confidentiality level of the set, with exit code 1 if anything is wrong.
- Example: the synthetic dataset [`examples/demo-data/`](../examples/demo-data/) has one
  `NIP_2026-10-09_NN_meta.json` per data file (generated by `examples/make_demo_data.py`).
- Plotter shows the missing mandatory fields of each loaded experiment (e.g. "sample ID
  missing") instead of refusing the file.
- Later: SHACL shapes on the RO-Crate and a FAIR assessment tool (e.g. F-UJI) once packages are
  exchanged outside Materia Nova.

---

## Implementation plan

| Step | Content | Where |
|---|---|---|
| 1 | Agree on this document; define the electroless and electroplating blocks (§3.2) and the sample ID convention | surface-treatment team |
| 2 | PEOscillo writes `schema: 3`: `fiche.projet`, `fiche.procede`, `fiche.instrument`, `confidentialite`, `donnees` (from `acquisition.voies`) | PEOscillo |
| 3 | ✅ `vocab/` (JSON Schema, JSON-LD context, quantities, units), `core/metadata.py`, `tools/validate_meta.py`, metadata files for the synthetic demo dataset, tests | Plotter repo |
| 4 | Plotter reads `<experiment_id>_meta.json` on Load and Watch, shows it in the Data tab, stores it in the `.db`, and can **group populations by a metadata field** (e.g. `fiche.bain.pH`) instead of file-name tokens | Plotter |
| 5 | **Export RO-Crate** from a Plotter session (§5), with the confidentiality rules of §4 | Plotter |
| 6 | EMMO / CHAMEO terms in the mapping file; surface-treatment domain ontology if needed | with an ontology partner |

## Roadmap

- **Now**: internal use and the exchange format (steps 1–5).
- **Next**: exchange with partners (`consortium` level). Packages are checked against the JSON
  Schema and SHACL shapes.
- **Later**: public deposit (e.g. Zenodo) for `public` datasets with a DOI bound to the `uuid`,
  and the full EMMO mapping (step 6).
