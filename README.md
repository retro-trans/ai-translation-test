# AI Translation Test

A test of how well AI models translate Japanese game scripts into English. Each script is translated twice by each model:

- **Non-pipeline:** the model translates on its own, with a glossary and internet access.
- **Pipeline:** the model follows the translation pipeline in [work/pipelines/Pipeline.md](work/pipelines/Pipeline.md): groundwork research, drafting in slices, then accuracy, editorial and proofreading reviews.

**Comparison site:** https://retro-trans.github.io/ai-translation-test/

Each page shows the Japanese source beside every model's English. You can hide columns, and the index lets you switch between scripts and runs.

## Test scripts

| Script | Input | Notes |
|---|---|---|
| Cross Hermit | `work/input/cross-hermit-letter-and-first-dialogue.ja.json` | Letter and first dialogue, 256 rows |
| Ikusa Megami Verita | `work/input/Ikusa_megami_verita_SP3904.txt` | Scene SP3904, 222 lines. Adult content (explicit scene). |
| Super Robot Wars 4 | `work/input/srw4-stage38-41.ja.json` | Stages 38–41, 200 messages taken from the SNES ROM. Includes a human reference: the Aeon Genesis fan translation, in `work/input/reference/`. |

## Layout

| Path | Contents |
|---|---|
| `work/input/` | Source scripts, plus `reference/`: human translations used for scoring, which translators must not read. |
| `work/glossary/` | One glossary per script: names, terms and sources. |
| `work/pipelines/` | The translation pipeline. |
| `work/output/<model>/` | Each model's translations. Pipeline runs also have a review record. |
| `work/comparison/` | The generated HTML comparison pages (the site). |
| `tools/build_comparison.py` | Rebuilds the comparison pages. |
| `tools/srw4_extract.py` | Extracts the SRW4 script and the reference from the ROMs. |
| `docs/` | Notes. `srw4-rom-notes.md` documents the SRW4 ROM text format. |

## Rebuilding

```sh
python tools/build_comparison.py all
```

The ROM files are not included. To re-run `tools/srw4_extract.py`, put your own copies of `Dai-4-ji Super Robot Taisen (Japan).sfc` and `Super Robot Wars 4 (English v1.0).sfc` in the project root.

To preview the site locally:

```sh
python -m http.server 8791 --directory work
```

Then open http://localhost:8791/comparison/index.html.

## Notes

Game text belongs to its rights holders and is included for research and comparison only. The SRW4 human reference is the Aeon Genesis fan translation (v1.0).
