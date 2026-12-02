# An AI agent analyses a PEO bath: a recorded session

A real run, summarised call by call: an AI agent receives one request, checks a chemical inventory, analyses six
plasma electrolytic oxidation (PEO) runs in Plotter, and hands back a link with which a scientist
can check every step. It was recorded on 2 December 2026, at the first attempt, in 14 seconds and
12 tool calls.

> **Everything the agent worked on is synthetic.** The runs, the bath ageing and the stock are
> invented by [`make_demo.py`](../examples/peo-agent-demo/make_demo.py). This page shows how the
> software works. It is not a scientific result on PEO baths.

| | |
|---|---|
| Agent | Claude Code 2.1.334, model Claude Sonnet 5.5, with no tool other than the two MCP servers below: no file access, no code execution |
| Inventory | [inventaire-chimique](https://github.com/bdv89/inventaire-chimique), read-only MCP server, 20 fictitious products |
| Analysis | Plotter 0.7.0, MCP server |
| Data | 6 runs of 20 min, one file each, with the experiment record of each run |

## The request

> We are preparing a new plasma electrolytic oxidation (PEO) run in our silicate-phosphate bath, and we want to know how much the bath has changed with use.
>
> 1. The new bath is 20 L with 10 g/L sodium metasilicate pentahydrate, 8 g/L trisodium phosphate dodecahydrate and 2 g/L potassium hydroxide. Check in the inventory whether we have enough of each product.
> 2. In Plotter, open the six PEODEMO runs. The runs of 12 January were made in the fresh bath, those of 26 January in the same bath after ageing. Tell me whether the files are unmodified since they were recorded.
> 3. Plot the plateau voltage (U_med_pos, in V) against time (t_s, in s) for the six runs.
> 4. For each run, extract the plateau voltage (mean of U_med_pos from 600 s on) and the electrical energy (integral of P_mean_W over t_s, in J). Give the statistics of both for the fresh and the aged bath.
> 5. Save the session as "peo_bath_ageing" and give me a share link so that I can check your work.
>
> Finish with a short report (under 200 words, plus one table), and say what these data do not allow us to conclude.

## What the agent did

| # | Server | Call | Outcome |
|---|---|---|---|
| 1 | inventory | `search("metasilicate")` | 1 bottle, 1000 g |
| 2 | inventory | `search("phosphate")` | 2 products; the right one is a 250 g bottle |
| 3 | inventory | `search("potassium hydroxide")` | 2 bottles of 1000 g |
| 4 | plotter | `list_share` | 6 data files |
| 5 | plotter | `open_files` (the 6 runs) | loaded, `integrity: match` for each |
| 6 | plotter | `describe` (first run, 41 rows) | columns and orders of magnitude |
| 7 | plotter | `plot(t_s, U_med_pos)` | figure and ranges, 6 curves |
| 8 | plotter | `extract("Mean", U_med_pos, t_s ≥ 600)` | one plateau voltage per run |
| 9 | plotter | `extract("Integral", P_mean_W over t_s)` | one energy per run |
| 10 | plotter | `stats(group_by=[3])` | n, mean and SD per day of experiment |
| 11 | plotter | `save("peo_bath_ageing")` | session saved, 6 files |
| 12 | plotter | `share` | link valid 90 days |

## Its answer

Quoted in full; only the address of the link is masked.

> **Inventory (20 L bath):** all three products are in stock.
>
> | Product | Needed | In stock |
> |---|---|---|
> | Na₂SiO₃·5H₂O | 200 g | 1000 g |
> | Na₃PO₄·12H₂O | 160 g | 250 g (the Na₂HPO₄ in stock is a different compound) |
> | KOH | 40 g | 2 × 1000 g |
>
> The phosphate stock leaves a margin of only 90 g.
>
> **Files:** all six loaded and the sha256 integrity check returned "match" for each. None has been modified since it was recorded.
>
> **Results** (n = 3 per bath; ± is the sample SD):
>
> | Bath | Plateau U (V, mean from 600 s) | Energy (MJ) |
> |---|---|---|
> | Fresh (12 Jan) | 440.3 ± 1.5 | 1.240 ± 0.0003 |
> | Aged (26 Jan) | 404.7 ± 2.2 | 1.135 ± 0.010 |
>
> In the aged bath the plateau voltage is about 35.5 V lower (−8%). The energy is about 105 kJ lower (−8.5%). The plot shows two clearly separated groups of curves.
>
> **What the data do not allow us to conclude:**
> - Why the bath changed. Nothing here separates the causes (composition drift, water loss, temperature, or dissolved Al or other ions), because there are no bath measurements (conductivity, pH, temperature).
> - Whether the ageing is the only difference between the two dates. Each bath was tested on a single day, and electrode or setup changes are not excluded.
> - Anything about coating quality. There are no thickness or morphology data.
> - How the bath behaves as it ages further. There are only two time points, and n = 3 per point is small.
>
> **Files:** the session is saved as `peo_bath_ageing.db`, and the share link is `http://<demo server>/?share=…` (expires 2027-03-02).

## Checking the agent's work

Opening the link in a browser gives the scientist the session itself, not a picture of it: the
curves, the extracted values and the statistics can be explored and redone.

![The session reopened from the agent's link: three fresh-bath runs near 440 V, three aged-bath runs near 405 V](screenshots/09-agent-figure.png)

**Provenance** (in the header) shows which files were used, that they are unchanged since they were
recorded, and each call the agent made in Plotter, with its parameters. The same information is in
the saved file ([PROVENANCE.md](PROVENANCE.md)).

![The provenance panel: six files with their checksum, and the journal of the agent](screenshots/10-agent-provenance.png)

The numbers were also recomputed from the CSV files with a separate script, without Plotter: the
means and standard deviations are the same.

## What this demo does not show

- **An easy case.** Clean files, a precise request that names the columns, and a clear effect put
  there on purpose. One recorded run says nothing about how often an agent succeeds.
- **No closed loop.** The agent analyses; it does not choose or start an experiment.
- **The journal covers Plotter only.** The inventory queries are not in it: they appear here because
  the conversation was recorded.
- **The agent does not read the experiment record.** Plotter stores it and checks the checksum, but its
  tools do not return the bath composition, pH or age: the request had to say which bath was aged.
- **The file format is close to PEOscillo's, not identical.** The tables have the columns of its
  per-series summary plus `P_mean_W`, added here. PEOscillo records the checksum of the raw captures,
  not of that summary. Raw captures are shown in
  [PEO-showcase](https://github.com/bdv89/PEO-showcase).
- **The figure is a working figure.** The agent does not set axis titles or a legend; the scientist does it in
  the browser.
- **No authentication.** The client name in the journal is the one the agent declares.

## Reproduce it

See [`examples/peo-agent-demo/`](../examples/peo-agent-demo/README.md). The data are identical at each
generation. The agent's wording and the order of its calls will vary.
