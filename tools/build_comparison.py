"""Build the side-by-side translation comparison pages and their index.

Usage: python tools/build_comparison.py all
       python tools/build_comparison.py <project> non-pipeline|pipeline [output.html]

"all" rebuilds every project/mode page that has at least one model output, then
work/comparison/index.html, which lets you pick the script and run to view. Building a single
page to its default path also refreshes the index. Each page has checkboxes to show or hide model
columns; the choice is remembered in the browser and shared by every page.

Projects (see PROJECTS below):
  cross-hermit                 work/input/cross-hermit-*.ja.json rows vs work/output/<model>/<mode>.en.json
  ikusa-megami-verita-sp3904   work/input/Ikusa_megami_verita_SP3904.txt lines vs
                               work/output/<model>/ikusa-megami-verita/Ikusa_megami_verita_SP3904[.pipeline].en.txt
  srw4-stage38-41              work/input/srw4-stage38-41.ja.json rows vs
                               work/output/<model>/srw4/srw4-stage38-41[.pipeline].en.json, plus a human
                               reference column from work/input/reference/srw4-stage38-41.en-human.json

Writes work/comparison/<project>-<mode>.html with the Japanese in the first column and one
column per model that has an output for that mode.
"""
import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(ROOT, "work")

# Column order and display names; any other model folder is appended under its folder name.
MODELS = [
    ("gpt-6-luna", "GPT-6 Luna"),
    ("gpt-6.2-sol", "GPT-6.2 Sol"),
    ("gpt-6.2-astra", "GPT-6.2 Astra"),
    ("claude-sonnet-5.5", "Claude Sonnet 5.5"),
    ("claude-opus-5.5", "Claude Opus 5.5"),
    ("claude-fable-5.2", "Claude Fable 5.2"),
    ("gemini-4-hydrogen-high", "Gemini 4 Hydrogen (High)"),
    ("gemini-4-neon-high", "Gemini 4 Neon (High)"),
    ("gemini-4-carbon-high", "Gemini 4 Carbon (High)"),
    ("deepseek-flash", "DeepSeek Flash"),
    ("deepseek-v4-pro", "DeepSeek V4 Pro"),
]

CSS = """  :root {{ color-scheme: light dark; --bg:#f4f3ed; --panel:#fffef8; --ink:#212c29; --muted:#4c625b; --line:#d4ded6; --band:#e5eee4; --head:#23463d; --head-ink:#fff; --link:#1c624b; --focus:#457a65; }}
  @media (prefers-color-scheme: dark) {{ :root {{ --bg:#171e1b; --panel:#202a26; --ink:#edf1eb; --muted:#b4c7bf; --line:#41524b; --band:#293c34; --head:#305044; --link:#a6e0c2; --focus:#9bd3b6; }} }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--ink); font:16px/1.5 "Segoe UI",system-ui,sans-serif; }}
  main {{ max-width:1700px; margin:auto; padding:clamp(16px,3vw,48px); }}
  h1 {{ font-size:clamp(1.6rem,3.6vw,2.65rem); line-height:1.1; margin:0 0 .45em; }}
  .summary {{ color:var(--muted); margin:0; }}
  nav {{ display:flex; gap:.5rem 1.25rem; flex-wrap:wrap; margin:1.2rem 0; }}
  a {{ color:var(--link); text-underline-offset:.18em; }}
  a:focus-visible, .table-view:focus-visible {{ outline:2px solid var(--focus); outline-offset:3px; }}
  table {{ width:100%; table-layout:fixed; border-spacing:0; background:var(--panel); border:1px solid var(--line); }}
  thead th {{ position:sticky; top:0; z-index:1; padding:.7rem .85rem; text-align:left; background:var(--head); color:var(--head-ink); }}
  td, tbody th {{ padding:.75rem .85rem; text-align:left; vertical-align:top; font-weight:400; border-bottom:1px solid var(--line); }}
  .dialogue td {{ border-inline-start:1px solid var(--line); }}
  .chapter th {{ background:var(--band); font-weight:650; }}
  .chapter span {{ color:var(--muted); font-size:.84rem; margin-inline-start:.4rem; font-weight:400; }}
  .location {{ display:flex; gap:.6rem; color:var(--muted); font-size:.78rem; font-variant-numeric:tabular-nums; margin-bottom:.35rem; }}
  .script {{ white-space:pre-wrap; overflow-wrap:anywhere; }}
  .script[lang=ja] {{ font-family:"Yu Gothic","Meiryo","Hiragino Sans",sans-serif; line-height:1.65; }}
  .location, tbody {{ scroll-margin-top:3.5rem; }}
  tr:has(.location:target) {{ background:var(--band); }}
  @media (max-width:850px) {{
    .table-view {{ overflow-x:auto; max-height:78vh; }}
    table {{ min-width:var(--table-min, {min_width}px); }}
  }}
  @media print {{
    main {{ padding:0; }}
    thead th {{ position:static; }}
    .table-view {{ overflow:visible; max-height:none; }}
    table {{ min-width:0; }}
    .dialogue {{ break-inside:avoid; }}
  }}"""


def esc(text):
    return html.escape(text, quote=True)


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def read_lines(path):
    with open(path, encoding="utf-8-sig") as f:
        return f.read().replace("\r\n", "\n").rstrip("\n").split("\n")


VERITA_DIR = "ikusa-megami-verita"
VERITA_FILE = "Ikusa_megami_verita_SP3904"

# Extra styles used by the text-script pages (file links under a <details>).
TXT_CSS = """.files { display:flex; flex-wrap:wrap; gap:.45rem 1rem; margin:.55rem 0; }
details { margin:1rem 0; }
summary { cursor:pointer; }"""


# Column picker and "back to index" link, shared by every comparison page.
CONTROLS_CSS = """.back { margin:0 0 .75rem; font-size:.9rem; }
.pipeline-note { margin-top:.35rem; }
.columns { display:flex; flex-wrap:wrap; align-items:center; gap:.35rem 1.1rem; margin:1rem 0; padding:.5rem .9rem .7rem; border:1px solid var(--line); border-radius:6px; background:var(--panel); }
.columns[hidden] { display:none; }
.columns legend { padding:0 .35rem; color:var(--muted); font-size:.8rem; }
.columns label { display:inline-flex; align-items:center; gap:.4rem; cursor:pointer; font-size:.92rem; }
.columns input { accent-color:var(--focus); margin:0; }
.column-actions { display:inline-flex; align-items:center; gap:.5rem; margin-inline-start:auto; color:var(--muted); font-size:.82rem; font-variant-numeric:tabular-nums; }
.column-actions button { font:inherit; padding:.15rem .65rem; border:1px solid var(--line); border-radius:4px; background:transparent; color:var(--link); cursor:pointer; }
.column-actions button:hover { background:var(--band); }
.column-actions button:focus-visible, .columns input:focus-visible { outline:2px solid var(--focus); outline-offset:2px; }"""

# Hides model columns: hidden model names are kept in localStorage, so the choice carries
# across pages and reloads. Without JavaScript the picker stays hidden and every column shows.
PAGE_JS = """<script>
(() => {
  if (window.top !== window) { const back = document.querySelector('.back'); if (back) back.remove(); }
  const picker = document.getElementById('columns');
  const table = document.querySelector('.table-view table');
  if (!picker || !table) return;
  const KEY = 'translation-test:hidden-columns';
  const boxes = [...picker.querySelectorAll('input[type=checkbox]')];
  const count = picker.querySelector('.count');
  const colgroup = table.querySelector('colgroup');
  let hidden;
  try { hidden = new Set(JSON.parse(localStorage.getItem(KEY)) || []); } catch (e) { hidden = new Set(); }
  function apply() {
    const show = boxes.map(b => !hidden.has(b.value));
    boxes.forEach((b, i) => { b.checked = show[i]; });
    const n = show.filter(Boolean).length;
    for (const row of table.rows) {
      if (row.classList.contains('chapter')) { row.cells[0].colSpan = n + 1; continue; }
      show.forEach((s, i) => { const cell = row.cells[i + 1]; if (cell) cell.hidden = !s; });
    }
    colgroup.innerHTML = (n ? '<col style="width:' + (n <= 3 ? 27 : 19) + '%">' : '<col>') + '<col>'.repeat(n);
    table.style.setProperty('--table-min', (n <= 3 ? 790 : 200 * (n + 1)) + 'px');
    count.textContent = n + ' of ' + boxes.length + ' shown';
    try { localStorage.setItem(KEY, JSON.stringify([...hidden])); } catch (e) {}
  }
  picker.addEventListener('change', e => {
    const box = e.target;
    if (box.type !== 'checkbox') return;
    if (box.checked) hidden.delete(box.value); else hidden.add(box.value);
    apply();
  });
  picker.addEventListener('click', e => {
    const action = e.target.dataset && e.target.dataset.show;
    if (!action) return;
    boxes.forEach(b => { if (action === 'all') hidden.delete(b.value); else hidden.add(b.value); });
    apply();
  });
  picker.hidden = false;
  apply();
})();
</script>"""


def column_picker(columns):
    boxes = "\n".join(f'<label><input type="checkbox" value="{esc(name)}" checked> {esc(name)}</label>'
                      for name, _ in columns)
    return ('<fieldset class="columns" id="columns" hidden><legend>Model columns</legend>\n' + boxes +
            '\n<span class="column-actions"><span class="count" aria-live="polite"></span>'
            '<button type="button" data-show="all">Show all</button>'
            '<button type="button" data-show="none">Hide all</button></span>\n</fieldset>')


def page_end():
    return "</main>\n" + PAGE_JS + "\n</body>\n</html>"


def model_order(exists):
    known = dict(MODELS)
    folders = sorted(d for d in os.listdir(os.path.join(WORK, "output")) if exists(d))
    order = [m for m, _ in MODELS if m in folders] + [d for d in folders if d not in known]
    return [(m, known.get(m, m)) for m in order]


def head(title, ncol, extra_css=""):
    css = CSS.format(min_width=790 if ncol <= 4 else 200 * ncol)
    if extra_css:
        css += "\n" + extra_css
    css += "\n" + CONTROLS_CSS
    return ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"<title>{esc(title)}</title>\n<style>\n{css}\n</style>\n</head>\n<body>\n<main>\n"
            '<p class="back"><a href="index.html">← All comparisons</a></p>')


def table_open(columns):
    jp_width = 27 if len(columns) <= 3 else 19
    return ('<div class="table-view" tabindex="0" role="region" aria-label="Side-by-side translations">\n'
            '<table aria-describedby="summary">\n'
            f'<colgroup><col style="width:{jp_width}%">' + "<col>" * len(columns) + "</colgroup>\n"
            '<thead><tr><th scope="col">Original Japanese</th>'
            + "".join(f'<th scope="col">{esc(name)}</th>' for name, _ in columns) + "</tr></thead>")


def build_cross_hermit(mode):
    source = load(os.path.join(WORK, "input", "cross-hermit-letter-and-first-dialogue.ja.json"))
    rows = source["rows"]
    out_path = lambda m: os.path.join(WORK, "output", m, f"{mode}.en.json")
    columns = []
    for model, name in model_order(lambda d: os.path.isfile(out_path(d))):
        out = load(out_path(model))["rows"]
        by_line = {r["line"]: r for r in out}
        problems = [r["line"] for r in rows
                    if r["line"] not in by_line
                    or (by_line[r["line"]]["file"], by_line[r["line"]]["slot"]) != (r["file"], r["slot"])]
        if problems or len(out) != len(rows):
            sys.exit(f"{model}: {len(out)} rows, mismatched lines {problems[:10]}")
        columns.append((name, {n: r["target"] for n, r in by_line.items()}))

    ncol = len(columns) + 1
    label = "Non-pipeline" if mode == "non-pipeline" else "Pipeline"
    out = [head(f"{source['game']} | {label} translation comparison", ncol)]
    w = out.append
    w(f"<h1>{esc(source['game'])} translation comparison</h1>")
    w(f'<p class="summary" id="summary">{label} run · {len(rows)} Japanese script rows · '
      f'{len(columns)} English translations</p>')
    w('<nav aria-label="Chapters">' + "\n".join(
        f'<a href="#{esc(s["id"])}">{esc(s["label"])}</a>' for s in source["sections"]) + "</nav>")
    w(column_picker(columns))
    w(table_open(columns))
    for s in source["sections"]:
        sec = [r for r in rows if r["file"] == s["file"] and s["first_slot"] <= r["slot"] <= s["last_slot"]]
        w(f'<tbody id="{esc(s["id"])}"><tr class="chapter"><th scope="rowgroup" colspan="{ncol}">'
          f'{esc(s["label"])} <span>{len(sec)} rows</span></th></tr>')
        for r in sec:
            n = r["line"]
            cells = "".join(f'<td class="script" lang="en">{esc(t[n])}</td>' for _, t in columns)
            w(f'<tr class="dialogue"><th scope="row"><span class="location" id="line-{n}">'
              f'<a href="#line-{n}" aria-label="Link to line {n}">Line {n}</a><span>Slot {r["slot"]}</span>'
              f'</span><span class="script" lang="ja">{esc(r["source"])}</span></th>{cells}</tr>')
        w("</tbody>")
    w("</table>\n</div>\n" + page_end())
    return out, len(rows), columns


def build_verita(mode):
    src_rel = f"input/{VERITA_FILE}.txt"
    lines = read_lines(os.path.join(WORK, src_rel))
    suffix = ".en.txt" if mode == "non-pipeline" else ".pipeline.en.txt"
    rel = lambda m: f"output/{m}/{VERITA_DIR}/{VERITA_FILE}{suffix}"
    review_rel = lambda m: f"output/{m}/{VERITA_DIR}/{VERITA_FILE}.pipeline.review.json"
    columns, models = [], []
    for model, name in model_order(lambda d: os.path.isfile(os.path.join(WORK, rel(d)))):
        out = read_lines(os.path.join(WORK, rel(model)))
        if len(out) != len(lines):
            sys.exit(f"{model}: {len(out)} lines, source has {len(lines)}")
        columns.append((name, dict(enumerate(out, 1))))
        models.append((model, name))

    ncol = len(columns) + 1
    out = [head(f"Ikusa Megami Verita | SP3904 {mode} comparison", ncol, TXT_CSS)]
    w = out.append
    w("<h1>Ikusa Megami Verita · SP3904</h1>")
    w(f'<p class="summary" id="summary">{"Non-pipeline" if mode == "non-pipeline" else "Pipeline"} '
      f"translation comparison · {len(lines)} source lines</p>")
    links = f'<div class="files"><a href="../{src_rel}">Japanese TXT</a> ' + " ".join(
        f'<a href="../{rel(m)}">{esc(n)} TXT</a>' for m, n in models) + "</div>"
    if mode == "pipeline":
        reviews = [(m, n) for m, n in models if os.path.isfile(os.path.join(WORK, review_rel(m)))]
        if reviews:
            links += '<div class="files">' + " ".join(
                f'<a href="../{review_rel(m)}">{esc(n)} review</a>' for m, n in reviews) + "</div>"
    w(f"<details><summary>Script files</summary>{links}</details>")
    w(column_picker(columns))
    w(table_open(columns))
    w("<tbody>")
    for n, src in enumerate(lines, 1):
        cells = "".join(f'<td class="script" lang="en">{esc(t[n])}</td>' for _, t in columns)
        w(f'<tr class="dialogue"><th scope="row"><span class="location" id="line-{n}">'
          f'<a href="#line-{n}">Line {n}</a></span><span class="script" lang="ja">{esc(src)}</span></th>{cells}</tr>')
    w("</tbody>\n</table>\n</div>\n" + page_end())
    return out, len(lines), columns


SRW4_NAME = "srw4-stage38-41"
SRW4_HUMAN = "Human reference (Aeon Genesis)"
SRW4_CSS = TXT_CSS + """
td.human { background:var(--band); }
.variant { border:1px solid var(--line); border-radius:3px; padding:0 .3rem; }"""


def build_srw4(mode):
    source = load(os.path.join(WORK, "input", f"{SRW4_NAME}.ja.json"))
    human = load(os.path.join(WORK, "input", "reference", f"{SRW4_NAME}.en-human.json"))
    rows = source["rows"]
    fname = f"{SRW4_NAME}.en.json" if mode == "non-pipeline" else f"{SRW4_NAME}.pipeline.en.json"
    out_path = lambda m: os.path.join(WORK, "output", m, "srw4", fname)
    columns, models = [], []
    for model, name in model_order(lambda d: os.path.isfile(out_path(d))):
        out = load(out_path(model))["rows"]
        by_line = {r["line"]: r for r in out}
        problems = [r["line"] for r in rows
                    if r["line"] not in by_line
                    or (by_line[r["line"]]["table"], by_line[r["line"]]["slot"]) != (r["table"], r["slot"])]
        if problems or len(out) != len(rows):
            sys.exit(f"{model}: {len(out)} rows, mismatched lines {problems[:10]}")
        columns.append((name, {n: r["target"] for n, r in by_line.items()}))
        models.append((model, name))
    if not columns:
        sys.exit(f"no {mode} translations yet")
    ref = {r["line"]: r["reference"] for r in human["rows"]}
    columns.insert(0, (SRW4_HUMAN, ref))

    ncol = len(columns) + 1
    label = "Non-pipeline" if mode == "non-pipeline" else "Pipeline"
    out = [head(f"Super Robot Wars 4 | {label} translation comparison", ncol, SRW4_CSS)]
    w = out.append
    w("<h1>Super Robot Wars 4 · Stages 38–41</h1>")
    w(f'<p class="summary" id="summary">{label} run · {len(rows)} Japanese messages · '
      f"{len(columns) - 1} model translations beside the human fan translation "
      "(Aeon Genesis v1.0). Placeholders such as {PLAYER} are names the game fills in; "
      '"variant" marks alternative lines for different protagonists.</p>')
    w('<nav aria-label="Stages">' + "\n".join(
        f'<a href="#stage-{s["stage"]}">Stage {s["stage"]}: {esc(s["title_ja"])}</a>'
        for s in source["sections"]) + "</nav>")
    files = [("Japanese JSON", f"input/{SRW4_NAME}.ja.json"),
             ("Human reference JSON", f"input/reference/{SRW4_NAME}.en-human.json"),
             ("Glossary", f"glossary/{SRW4_NAME}.en.json")]
    for model, name in models:
        files.append((f"{name} JSON", os.path.relpath(out_path(model), WORK).replace(os.sep, "/")))
        review = os.path.join(WORK, "output", model, "srw4", f"{SRW4_NAME}.pipeline.review.json")
        if mode == "pipeline" and os.path.isfile(review):
            files.append((f"{name} review", f"output/{model}/srw4/{SRW4_NAME}.pipeline.review.json"))
    w('<details><summary>Script files</summary><div class="files">' + " ".join(
        f'<a href="../{esc(p)}">{esc(t)}</a>' for t, p in files) + "</div></details>")
    w(column_picker(columns))
    w(table_open(columns))
    for s in source["sections"]:
        sec = [r for r in rows if r["stage"] == s["stage"]]
        w(f'<tbody id="stage-{s["stage"]}"><tr class="chapter"><th scope="rowgroup" colspan="{ncol}">'
          f'Stage {s["stage"]} · {esc(s["title_ja"])} ({esc(s["title_en_fan"])}) <span>{len(sec)} rows</span></th></tr>')
        for r in sec:
            n = r["line"]
            cells = "".join(
                f'<td class="script{" human" if name == SRW4_HUMAN else ""}" lang="en">{esc(t[n])}</td>'
                for name, t in columns)
            variant = '<span class="variant">variant</span>' if r.get("protagonist_variant") else ""
            w(f'<tr class="dialogue"><th scope="row"><span class="location" id="line-{n}">'
              f'<a href="#line-{n}" aria-label="Link to line {n}">Line {n}</a>'
              f'<span>Table {r["table"]} · slot {r["slot"]}</span>{variant}'
              f'</span><span class="script" lang="ja">{esc(r["source"])}</span></th>{cells}</tr>')
        w("</tbody>")
    w("</table>\n</div>\n" + page_end())
    return out, len(rows), columns


PROJECTS = {
    "cross-hermit": build_cross_hermit,
    "ikusa-megami-verita-sp3904": build_verita,
    "srw4-stage38-41": build_srw4,
}

# Labels for the index page's script picker, in display order.
PROJECT_LABELS = {
    "cross-hermit": ("Cross Hermit", "Letter and first dialogue"),
    "ikusa-megami-verita-sp3904": ("Ikusa Megami Verita", "Scene SP3904"),
    "srw4-stage38-41": ("Super Robot Wars 4", "Stages 38–41, with human reference"),
}
MODES = [("non-pipeline", "Non-pipeline"), ("pipeline", "Pipeline")]

INDEX_CSS = """:root { color-scheme: light dark; --bg:#f4f3ed; --panel:#fffef8; --ink:#212c29; --muted:#4c625b; --line:#d4ded6; --band:#e5eee4; --head:#23463d; --head-ink:#fff; --link:#1c624b; --focus:#457a65; }
@media (prefers-color-scheme: dark) { :root { --bg:#171e1b; --panel:#202a26; --ink:#edf1eb; --muted:#b4c7bf; --line:#41524b; --band:#293c34; --head:#305044; --link:#a6e0c2; --focus:#9bd3b6; } }
* { box-sizing:border-box; }
html, body { height:100%; }
body { margin:0; display:flex; flex-direction:column; background:var(--bg); color:var(--ink); font:16px/1.5 "Segoe UI",system-ui,sans-serif; }
header { display:flex; flex-wrap:wrap; align-items:flex-end; gap:.9rem 2.2rem; padding:1rem clamp(16px,3vw,48px); background:var(--panel); border-bottom:1px solid var(--line); }
h1 { margin:0; font-size:1.35rem; line-height:1.2; }
h1 span { display:block; color:var(--muted); font-size:.85rem; font-weight:400; margin-top:.2rem; }
fieldset { border:0; margin:0; padding:0; min-width:0; }
legend { padding:0; margin-bottom:.35rem; color:var(--muted); font-size:.75rem; letter-spacing:.06em; text-transform:uppercase; }
.seg { display:inline-flex; flex-wrap:wrap; border:1px solid var(--line); border-radius:6px; overflow:hidden; }
.seg label { position:relative; }
.seg input { position:absolute; inset:0; opacity:0; margin:0; cursor:pointer; }
.seg span { display:block; padding:.4rem .95rem; border-inline-start:1px solid var(--line); line-height:1.25; }
.seg label:first-child span { border-inline-start:0; }
.seg small { display:block; color:var(--muted); font-size:.75rem; }
.seg input:checked + span { background:var(--head); color:var(--head-ink); }
.seg input:checked + span small { color:inherit; opacity:.8; }
.seg input:focus-visible + span { outline:2px solid var(--focus); outline-offset:-3px; }
.seg input:disabled { cursor:not-allowed; }
.seg input:disabled + span { opacity:.45; }
.open { margin-inline-start:auto; align-self:center; color:var(--link); font-size:.9rem; text-underline-offset:.18em; }
iframe { flex:1; width:100%; border:0; background:var(--bg); }
.open.about + .open { margin-inline-start:0; }"""

INDEX_JS = """<script>
(() => {
  const pages = JSON.parse(document.getElementById('pages').textContent);
  const form = document.getElementById('picker');
  const frame = document.getElementById('view');
  const open = document.getElementById('open');
  function show() {
    const project = form.elements.script.value;
    const modes = pages[project].modes;
    for (const r of form.elements.run) r.disabled = !modes[r.value];
    if (!modes[form.elements.run.value]) {
      const first = [...form.elements.run].find(r => !r.disabled);
      if (first) first.checked = true;
    }
    const mode = form.elements.run.value;
    const file = modes[mode];
    if (frame.getAttribute('src') !== file) frame.src = file;
    frame.title = pages[project].title + ', ' + mode + ' comparison';
    open.href = file;
    try { history.replaceState(null, '', '#' + project + '/' + mode); } catch (e) {}
  }
  const [project, mode] = decodeURIComponent(location.hash.slice(1)).split('/');
  if (pages[project]) form.elements.script.value = project;
  if (mode) form.elements.run.value = mode;
  form.addEventListener('change', show);
  show();
})();
</script>"""


def build_index():
    comp = os.path.join(WORK, "comparison")
    pages = {}
    for project, (title, subtitle) in PROJECT_LABELS.items():
        modes = {m: f"{project}-{m}.html" for m, _ in MODES
                 if os.path.isfile(os.path.join(comp, f"{project}-{m}.html"))}
        if modes:
            pages[project] = {"title": title, "modes": modes}
    if not pages:
        return None
    first = next(iter(pages))
    scripts = "\n".join(
        f'<label><input type="radio" name="script" value="{p}"{" checked" if p == first else ""}>'
        f'<span>{esc(PROJECT_LABELS[p][0])}<small>{esc(PROJECT_LABELS[p][1])}</small></span></label>'
        for p in pages)
    runs = "\n".join(
        f'<label><input type="radio" name="run" value="{m}"{" checked" if i == 0 else ""}>'
        f'<span>{esc(label)}</span></label>' for i, (m, label) in enumerate(MODES))
    first_file = next(iter(pages[first]["modes"].values()))
    doc = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
           '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
           f"<title>Translation Test | Comparisons</title>\n<style>\n{INDEX_CSS}\n</style>\n</head>\n<body>\n"
           '<header>\n<h1>Translation comparisons<span>Japanese source beside each model\'s English</span></h1>\n'
           '<form id="picker" class="pickers" style="display:contents">\n'
           f'<fieldset><legend>Script</legend><div class="seg">\n{scripts}\n</div></fieldset>\n'
           f'<fieldset><legend>Run</legend><div class="seg">\n{runs}\n</div></fieldset>\n'
           '</form>\n'
           '<a class="open about" href="pipeline.html" target="view">What is the pipeline?</a>\n'
           f'<a class="open" id="open" href="{first_file}" target="_blank" rel="noopener">Open on its own page ↗</a>\n'
           '</header>\n'
           f'<iframe id="view" name="view" src="{first_file}" title="Comparison"></iframe>\n'
           f'<script type="application/json" id="pages">{json.dumps(pages)}</script>\n'
           f"{INDEX_JS}\n</body>\n</html>\n")
    dest = os.path.join(comp, "index.html")
    with open(dest, "w", encoding="utf-8", newline="\n") as f:
        f.write(doc)
    return dest


PIPELINE_MD = os.path.join(WORK, "pipelines", "Pipeline.md")
PIPELINE_CSS = """.doc { max-width:58rem; }
.doc h2 { font-size:1.2rem; margin:2rem 0 .5rem; padding-bottom:.3rem; border-bottom:1px solid var(--line); }
.doc ul { padding-inline-start:1.3rem; margin:.4rem 0; }
.doc li { margin:.35rem 0; }
.doc code { font-size:.92em; background:var(--band); padding:0 .25rem; border-radius:3px; }
.intro { background:var(--panel); border:1px solid var(--line); border-radius:6px; padding:.8rem 1rem; margin:1rem 0 1.5rem; }"""


def pipeline_note(mode):
    if mode == "pipeline":
        text = ('In this run each model followed the translation pipeline: groundwork research, drafting in '
                'slices, then accuracy, editorial and proofreading reviews. '
                '<a href="pipeline.html">Read the pipeline rules</a>.')
    else:
        text = ('In this run each model translated on its own, without the '
                '<a href="pipeline.html">translation pipeline</a>.')
    return f'<p class="summary pipeline-note">{text}</p>'


def inline_md(text):
    text = esc(text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    return re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)


def build_pipeline_page():
    """Render work/pipelines/Pipeline.md as work/comparison/pipeline.html."""
    if not os.path.isfile(PIPELINE_MD):
        return None
    with open(PIPELINE_MD, encoding="utf-8-sig") as f:
        lines = [ln.rstrip() for ln in f]
    body, open_list, open_sub = [], False, False

    def close(sub_only=False):
        nonlocal open_list, open_sub
        if open_sub:
            body.append("</ul></li>"); open_sub = False
        elif open_list and body and body[-1].startswith("<li>") and not body[-1].endswith("</li>"):
            body[-1] += "</li>"
        if not sub_only and open_list:
            body.append("</ul>"); open_list = False

    for ln in lines:
        if not ln.strip():
            continue
        m = re.match(r"^\s*([-+*])\s+(.*)$", ln)
        if m and m.group(1) == "+" and open_list:
            # "+" lines are sub-points of the bullet above them
            if not open_sub:
                body.append("<ul>"); open_sub = True
            body.append(f"<li>{inline_md(m.group(2))}</li>")
        elif m:
            if not open_list:
                body.append("<ul>"); open_list = True
            else:
                close(sub_only=True)
            body.append(f"<li>{inline_md(m.group(2))}")
        else:
            close()
            heading = ln.strip().strip("*").rstrip(":")
            slug = re.sub(r"[^a-z0-9]+", "-", heading.lower()).strip("-")
            body.append(f'<h2 id="{slug}">{inline_md(heading)}</h2>')
    close()
    toc = " ".join(f'<a href="#{m.group(1)}">{m.group(2)}</a>'
                   for m in (re.match(r'<h2 id="([^"]+)">(.*)</h2>', b) for b in body) if m)
    doc = (head("Translation Test | The translation pipeline", 1, PIPELINE_CSS)
           + '\n<div class="doc">\n<h1>The translation pipeline</h1>\n'
           '<div class="intro">These are the rules the models followed in the <strong>pipeline</strong> run. '
           'In the <strong>non-pipeline</strong> run, each model translated the same script on its own, with '
           'the same glossary and internet access but none of these steps. Source: '
           '<a href="../pipelines/Pipeline.md">work/pipelines/Pipeline.md</a>.</div>\n'
           f'<nav aria-label="Sections">{toc}</nav>\n' + "\n".join(body)
           + "\n</div>\n</main>\n</body>\n</html>\n")
    dest = os.path.join(WORK, "comparison", "pipeline.html")
    with open(dest, "w", encoding="utf-8", newline="\n") as f:
        f.write(doc)
    return dest


def write_page(project, mode, dest=None):
    out, nrows, columns = PROJECTS[project](mode)
    at = next(i for i, s in enumerate(out) if s.startswith('<p class="summary"'))
    out.insert(at + 1, pipeline_note(mode))
    dest = dest or os.path.join(WORK, "comparison", f"{project}-{mode}.html")
    with open(dest, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")
    print(f"wrote {dest}: {nrows} rows x {len(columns)} models ({', '.join(n for n, _ in columns)})")


def main():
    if sys.argv[1:] == ["all"]:
        for project in PROJECTS:
            for mode, _ in MODES:
                try:
                    write_page(project, mode)
                except SystemExit as e:
                    print(f"skipped {project} {mode}: {e}")
        print(f"wrote {build_pipeline_page()}")
        print(f"wrote {build_index()}")
        return
    if len(sys.argv) < 3 or sys.argv[1] not in PROJECTS or sys.argv[2] not in ("non-pipeline", "pipeline"):
        sys.exit(__doc__)
    custom = sys.argv[3] if len(sys.argv) > 3 else None
    write_page(sys.argv[1], sys.argv[2], custom)
    if not custom:
        print(f"wrote {build_pipeline_page()}")
        print(f"wrote {build_index()}")


if __name__ == "__main__":
    main()
