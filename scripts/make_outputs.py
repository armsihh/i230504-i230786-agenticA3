"""Build the dashboard, report tables, ERRORS.csv draft and model-card numbers from results/.

    python scripts/make_outputs.py                # everything, from real (hf) runs only
    python scripts/make_outputs.py --force-errors # redraw ERRORS.csv (overwrites your edits)

Only reads results/ and traces/. Writes dashboard.html, report/*.tex, ERRORS.csv and
the numbers block in MODEL_CARD.md.
"""
import argparse
import csv
import html
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from harness.common import read_jsonl  # noqa: E402

GROUP, SEEDS = "G09", (13, 42, 2026)
VERSIONS = ("M0+A0", "M2+A0", "M0+A1", "M2+A1")
CODES = [f"E{i}" for i in range(1, 9)]


def runs(group, split, backend):
    """{config: {seed: (manifest, rows)}} for finished runs of one backend."""
    out = defaultdict(dict)
    for fp in sorted((ROOT / "results").glob(f"{group}_*_{split}_s*.json")):
        man = json.loads(fp.read_text())
        table = fp.with_suffix(".csv")
        if man["backend"] != backend or not table.exists():
            continue
        with open(table, encoding="utf-8") as f:
            out[man["config"]][man["seed"]] = (man, list(csv.DictReader(f)))
    return out


def mean(seed_runs, key):
    values = [man["summary"][key] for man, _ in seed_runs.values()]
    return sum(values) / len(values)


def cite_flags(split):
    """From the traces: what the model tried to cite, before the citation monitor acted."""
    out = defaultdict(Counter)
    manifests = {json.loads(p.read_text())["run_id"]: json.loads(p.read_text())
                 for p in (ROOT / "results").glob(f"{GROUP}_*_{split}_s*.json")}
    for run_id, man in manifests.items():
        trace = ROOT / "traces" / f"{run_id}.jsonl"
        if not trace.exists():
            continue
        for span in read_jsonl(trace):
            if span["name"] == "cite_check":
                a = span["attributes"]
                out[man["config"]]["turns"] += 1
                out[man["config"]]["flagged"] += bool(a.get("n_ungrounded"))
                out[man["config"]][a.get("action", "none")] += 1
    return out


# ------------------------------------------------------------------ dashboard
def bars(title, values, fmt):
    top = max([v for v in values.values() if v is not None] or [1]) or 1
    rows = []
    for name, v in values.items():
        width = 0 if v is None else 100 * v / top
        label = "no data" if v is None else fmt.format(v)
        rows.append(f"<div class='row'><b>{name}</b><div class='track'><div style='width:{width:.1f}%'></div></div>"
                    f"<span>{label}</span></div>")
    return f"<section><h2>{html.escape(title)}</h2>{''.join(rows)}</section>"


def dashboard(data, split, backend):
    flags = cite_flags(split)
    get = lambda key: {c: mean(data[c], key) if c in data else None for c in VERSIONS}
    charts = [
        bars("Composite score (0-100, higher is better)", get("score"), "{:.2f}"),
        bars("Accuracy", get("accuracy"), "{:.3f}"),
        bars("Tokens per turn (lower is better)", get("tokens_per_turn"), "{:.0f}"),
        bars("Latency p50, ms", get("latency_p50_ms"), "{:.0f}"),
        bars("Latency p95, ms", get("latency_p95_ms"), "{:.0f}"),
        bars("Turns where the model cited a document it never saw",
             {c: flags[c]["flagged"] / flags[c]["turns"] if flags[c]["turns"] else None for c in VERSIONS}, "{:.1%}"),
        bars("Memory recall", get("memory_recall"), "{:.3f}"),
        bars("Citation F1", get("citation_f1"), "{:.3f}"),
    ]
    seeds = {c: sorted(data[c]) for c in data}
    warning = "" if backend == "hf" else "<p class='warn'>MOCK DATA - not for submission</p>"
    page = f"""<!doctype html><meta charset="utf-8"><title>{GROUP} dashboard</title>
<style>body{{font-family:system-ui;margin:24px;background:#fff;color:#111}}main{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}
section{{border:1px solid #ccc;border-radius:8px;padding:12px}}h2{{font-size:14px;margin:0 0 8px}}.warn{{color:#b00;font-weight:700}}
.row{{display:grid;grid-template-columns:60px 1fr 70px;gap:8px;align-items:center;margin:4px 0;font-size:13px}}
.track{{background:#eee}}.track div{{height:14px;background:#2f6db5}}</style>
<h1>{GROUP}: four versions on the {split} set</h1>{warning}
<p>Mean over seeds {html.escape(str(seeds))}</p><main>{''.join(charts)}</main>"""
    (ROOT / "dashboard.html").write_text(page, encoding="utf-8")
    print("wrote dashboard.html (open it in a browser and take the screenshot)")


# ------------------------------------------------------------------ errors
def suggest(row, gold, answer, retrieved, memory_text):
    """A first guess at the error code, with the evidence. A person must confirm it."""
    cites = {c.split("@")[0] for c in answer["citations"]}
    want = {c.split("@")[0] for c in gold.get("citations", [])}
    got = {d.split("@")[0] for d in retrieved}
    evidence = f"gold={sorted(want)} cited={sorted(cites)} retrieved={sorted(got)}"
    codes = []
    if row["parse_ok"] == "0":
        codes.append("E8")
    if row["abstain_expected"] == "1" and row["abstained"] == "0":
        codes.append("E6")
    if want and not want & got:
        codes.append("E3" if gold.get("memory_dependent") else "E1")
    if row["abstain_expected"] == "0" and row["abstained"] == "1" and want & got:
        codes.append("E7")
    if gold.get("memory_dependent") and want & got and row["family"] == "T4" and cites & want:
        codes.append("E2")
    if cites - want:
        codes.append("E5")
    if not codes:
        codes.append("E7" if row["abstained"] == "1" else "E2" if row["family"] == "T4" else "E5")
    note = f"{evidence} | memory={memory_text[:90]!r} | answer={answer['answer'][:110]!r}"
    return codes[0], (codes[1] if len(codes) > 1 else ""), note.replace("\n", " ")


def errors(data, split, n, force):
    out = ROOT / "ERRORS.csv"
    if out.exists() and not force:
        print("ERRORS.csv already exists; kept (use --force-errors to redraw)")
        return
    sessions = {s["session_id"]: s for s in read_jsonl(ROOT / "harness" / "data" / f"{split}.jsonl")}
    pools = {}
    rng = random.Random(0)
    for config in VERSIONS:
        if SEEDS[0] not in data.get(config, {}):
            continue
        man, rows = data[config][SEEDS[0]]
        preds = {(p["session_id"], p["turn"]): p for p in read_jsonl(
            ROOT / "results" / f"{GROUP}_{config}_{split}_s{SEEDS[0]}.pred.jsonl")}
        memory = {}
        trace = ROOT / "traces" / f"{man['run_id']}.jsonl"
        if trace.exists():
            spans = read_jsonl(trace)
            turns = {s["trace_id"]: (s["attributes"]["session_id"], s["attributes"]["turn"])
                     for s in spans if s["name"] == "turn"}
            memory = {turns[s["trace_id"]]: s["attributes"].get("text", "") for s in spans
                      if s["name"] == "memory_read" and s["trace_id"] in turns}
        failed = [r for r in rows if r["correct"] == "0" or r["parse_ok"] == "0"
                  or r["cite_precision"] not in ("", "1.0")]
        rng.shuffle(failed)
        pools[config] = []
        for r in failed:
            key = (r["session_id"], int(r["turn"]))
            gold = sessions[key[0]]["turns"][key[1] - 1]["gold"]
            p = preds[key]
            code, second, note = suggest(r, gold, p["answer"], p["retrieved"], memory.get(key, ""))
            pools[config].append({"config": config, "seed": SEEDS[0], "session_id": key[0], "turn": key[1],
                                  "code": code, "secondary_code": second, "note": note})
    picked = []
    while len(picked) < n and any(pools.values()):      # take turns, so every version is represented
        for config in VERSIONS:
            if pools.get(config) and len(picked) < n:
                picked.append(pools[config].pop())
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["config", "seed", "session_id", "turn", "code", "secondary_code", "note"])
        w.writeheader()
        w.writerows(sorted(picked, key=lambda r: (r["config"], r["session_id"], r["turn"])))
    print(f"wrote ERRORS.csv with {len(picked)} SUGGESTED labels - open it and check every row yourself")


# ------------------------------------------------------------------ report
def tex(text):
    return text.replace("_", r"\_").replace("%", r"\%")


def report(data, backend):
    out = ROOT / "report"
    out.mkdir(exist_ok=True)
    from harness.common import load_config
    from harness.summarize import load, summarize_config
    cfg = load_config()
    rows = load(GROUP, "dev")
    base_tok = mean(data["M0+A0"], "tokens_per_turn") if "M0+A0" in data else None
    sessions = sorted({r["session_id"] for sr in rows.values() for rr in sr.values() for r in rr})
    rng = random.Random(0)                                   # same resamples as harness.summarize
    picks = [[rng.choice(sessions) for _ in sessions] for _ in range(1000)]
    res = {c: summarize_config(rows[c], cfg["scoring"]["weights"], base_tok, picks) for c in VERSIONS if c in data}

    main_rows = []
    for c, (pt, ci, _) in res.items():
        cells = " & ".join(f"{pt[m]:.2f} [{ci[m][0]:.2f}, {ci[m][1]:.2f}]"
                           for m in ("score", "accuracy", "citation_f1", "abstain_f1", "memory_recall"))
        main_rows.append(f"{c} & {cells} & {pt['tokens_per_turn']:.0f} \\\\")
    (out / "table_main.tex").write_text("\n".join(main_rows) + "\n")

    if len(res) == 4:
        b, mo, to, both = (res[k][2]["score"] for k in ("M0+A0", "M2+A0", "M0+A1", "M2+A1"))
        parts = []
        for name, xs in (
                ("Memory effect", [(x2 - x0 + x3 - x1) / 2 for x0, x1, x2, x3 in zip(b, to, mo, both)]),
                ("Training effect", [(x1 - x0 + x3 - x2) / 2 for x0, x1, x2, x3 in zip(b, to, mo, both)]),
                ("Interaction", [x3 - x2 - x1 + x0 for x0, x1, x2, x3 in zip(b, to, mo, both)])):
            xs = sorted(xs)
            parts.append(f"{name}: {sum(xs) / len(xs):+.2f} [{xs[25]:+.2f}, {xs[974]:+.2f}] points.")
        (out / "effects.tex").write_text(" ".join(parts) + "\n")

    stats_file = ROOT / "training_stats.json"
    hours = json.loads(stats_file.read_text())["gpu_hours"] if stats_file.exists() else None
    cost = []
    for c in VERSIONS:
        if c in data:
            train = "0" if c.endswith("A0") else (f"{hours:.2f}" if hours is not None else "--")
            cost.append(f"{c} & {mean(data[c], 'latency_p50_ms'):.0f} & {mean(data[c], 'latency_p95_ms'):.0f} & {train} \\\\")
    (out / "table_cost.tex").write_text("\n".join(cost) + "\n")

    ablation = []
    for label, group in (("no retrieval hint", "G09nohint"), ("at most 2 facts", "G09top2"),
                         ("default (12 facts, hint)", GROUP)):
        runs_ = runs(group, "dev", backend).get("M2+A1")
        if runs_:
            ablation.append(f"{label} & {mean(runs_, 'score'):.2f} & {mean(runs_, 'memory_recall'):.3f} & "
                            f"{mean(runs_, 'tokens_per_turn'):.0f} \\\\")
    (out / "table_ablation.tex").write_text("\n".join(ablation or ["-- & -- & -- & -- \\\\"]) + "\n")

    counts = defaultdict(Counter)
    if (ROOT / "ERRORS.csv").exists():
        with open(ROOT / "ERRORS.csv", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                counts[r["config"]][r["code"]] += 1
    (out / "table_errors.tex").write_text("\n".join(
        f"{c} & " + " & ".join(str(counts[c][e]) for e in CODES) + " \\\\" for c in VERSIONS) + "\n")
    if backend != "hf":
        print("WARNING: report tables were built from mock data")
    print("wrote report/*.tex")


def model_card(data):
    card = ROOT / "MODEL_CARD.md"
    stats_file = ROOT / "training_stats.json"
    if not card.exists() or not stats_file.exists():
        print("MODEL_CARD numbers not filled (no training_stats.json yet)")
        return
    s = json.loads(stats_file.read_text())
    lines = ["| Item | Value |", "| --- | --- |"] + [f"| {k} | {v} |" for k, v in s.items()]
    for config in ("M0+A0", "M0+A1"):
        if config in data:
            man = next(iter(data[config].values()))[0]
            lines.append(f"| {config} on dev: score / accuracy / citation F1 | {mean(data[config], 'score'):.2f} / "
                         f"{mean(data[config], 'accuracy'):.3f} / {mean(data[config], 'citation_f1'):.3f} |")
            if config == "M0+A1":
                lines.append(f"| adapter hash | {man['adapter_hash']} |")
    block = "<!-- numbers:start -->\n" + "\n".join(lines) + "\n<!-- numbers:end -->"
    text = card.read_text(encoding="utf-8")
    card.write_text(re.sub(r"<!-- numbers:start -->.*?<!-- numbers:end -->", lambda _: block, text, flags=re.S),
                    encoding="utf-8")
    print("filled the numbers in MODEL_CARD.md")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--backend", default="hf", help="'mock' only to test this script")
    p.add_argument("--force-errors", action="store_true")
    p.add_argument("--errors", type=int, default=60)
    a = p.parse_args()
    data = runs(GROUP, "dev", a.backend)
    if not data:
        raise SystemExit(f"No {a.backend} dev results in results/. Run scripts/run_experiments.py dev first.")
    dashboard(data, "dev", a.backend)
    errors(data, "dev", a.errors, a.force_errors)
    report(data, a.backend)
    model_card(data)


if __name__ == "__main__":
    main()
