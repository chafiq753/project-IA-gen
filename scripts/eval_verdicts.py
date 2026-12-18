"""Évalue les verdicts de l'agent sur un échantillon d'AraFacts.

Chaque appel (LLM, recherche, page) est mis en cache : relancer la même commande
reprend là où l'exécution s'est arrêtée, sans reconsommer de quota.
"""
import argparse
import ast
import csv
import hashlib
import json
import logging
import re
import threading
import time
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import unquote, urlsplit

import matplotlib
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)

from app.agents import extractor, judge, researcher
from app.config import GEMINI_MODELS
from app.graph.pipeline import pipeline
from app.llm import LLMError
from app.search.web import FACT_CHECKERS, SearchError, canonical_url, is_excluded

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

CACHE = Path("/data/processed/eval_cache")
ARAFACTS = Path("/data/raw/arafacts/Dataset/AraFacts 2/AraFacts 2.csv")
# Domaines relevés dans la colonne source_url d'AraFacts.
EXCLUDED = [
    "misbar.com", "fatabyyano.net", "factuel.afp.com", "verify-sy.com",
    "maharat-news.com",
    # Autres adresses du fact-checking de l'AFP : mêmes articles que factuel.afp.com.
    "factcheckarabic.afp.com", "factcheck.afp.com",
]
# Reprises possibles d'un article de ces sites ailleurs : signalées, pas exclues.
LEAK = re.compile(r"مسبار|فتبينوا|misbar|fatabyyano|factuel|factcheck\w*\.afp|maharat-news|verify-sy", re.I)
# Page de fact-checking, d'après son adresse ou son titre.
FACT_CHECK = re.compile(
    r"fact[-_ ]?check|factuel|desintox|désintox|hoax|debunk|تدقيق|تحقق من|ما حقيقة|ما صحة"
    r"|مسبار|فتبينوا|لا صحة ل",
    re.I,
)
LABELS = ["vrai", "faux", "trompeur", "non_verifiable"]
NAMES = ["Vrai", "Faux", "Trompeur", "Invérifiable"]
RETRY_WAITS = [20, 60, 120]

calls: Counter = Counter()
fact_checks: dict[tuple, dict] = {}
_lock = threading.Lock()


def _count(name: str) -> None:
    with _lock:
        calls[name] += 1


def _path(kind: str, *key) -> Path:
    digest = hashlib.sha256(json.dumps(key, ensure_ascii=False).encode()).hexdigest()
    return CACHE / kind / f"{digest}.json"


def _read(path: Path):
    return json.loads(path.read_text("utf-8")) if path.exists() else None


def _write(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(f".{uuid.uuid4().hex}.tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False), "utf-8")
    tmp.replace(path)


def load_exclusions(ids: set[str]) -> dict[str, frozenset[str]]:
    """Pour chaque affirmation : domaines exclus et URL citées par AraFacts."""
    csv.field_size_limit(10**9)
    exclusions = {}
    with ARAFACTS.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["ClaimID"] not in ids:
                continue
            urls = {row["source_url"]}
            for column in ("claim_urls", "evidence_urls", "evidence_urls.1"):
                if value := row[column].strip():
                    parsed = ast.literal_eval(value)
                    urls |= {parsed} if isinstance(parsed, str) else set(parsed)
            known = {canonical_url(u) for u in urls if u and "://" in u}
            exclusions[row["ClaimID"]] = frozenset([*EXCLUDED, *known])
    assert exclusions.keys() == ids
    return exclusions


def is_fact_check(url: str, title: str) -> bool:
    host = urlsplit(url).hostname or ""
    known = any(host == d or host.endswith("." + d) for d in FACT_CHECKERS)
    return known or bool(FACT_CHECK.search(f"{unquote(url)} {title}"))


def install_cache() -> None:
    """Remplace les appels externes des agents par des versions avec cache."""
    real_generate, real_search = extractor.generate, researcher.search
    real_fetch = researcher.fetch_text

    def generate(system, prompt, schema):
        path = _path("llm", GEMINI_MODELS, system, prompt, schema.model_json_schema())
        if (hit := _read(path)) is None:
            for wait in [*RETRY_WAITS, None]:
                _count("llm")
                try:
                    value, model = real_generate(system, prompt, schema)
                    break
                except LLMError as exc:
                    if wait is None or "quota quotidien" in str(exc):
                        raise
                    print(f"  {exc} ; nouvel essai dans {wait} s", flush=True)
                    time.sleep(wait)
            hit = {"value": value.model_dump(), "model": model}
            _write(path, hit)
        return schema.model_validate(hit["value"]), hit["model"]

    def search(query, language, excluded):
        path = _path("search", query, language, sorted(excluded))
        if (hit := _read(path)) is None:
            _count("search")
            hit = real_search(query, language, excluded)
            if hit:  # une recherche vide peut venir d'un moteur bloqué
                _write(path, hit)
            else:
                _count("search_empty")
        for r in hit:
            if is_fact_check(r["url"], r["title"]):
                fact_checks[(excluded, r["url"])] = {
                    "url": r["url"], "title": r["title"], "query": query
                }
        return hit

    def fetch_text(url, excluded):
        path = _path("page", url, sorted(excluded))
        if (hit := _read(path)) is None:
            hit = real_fetch(url, excluded)
            if hit is not None:
                _write(path, hit)
        return hit

    for module in (extractor, researcher, judge):
        module.generate = generate
    researcher.search, researcher.fetch_text = search, fetch_text


def overall(verdicts: list[dict]) -> str:
    """Un seul verdict par post, même si l'extracteur l'a découpé."""
    found = {v["verdict"] for v in verdicts}
    for label in ("faux", "trompeur", "non_verifiable"):
        if label in found:
            return label
    return "vrai" if found else "non_verifiable"


def code_version() -> str:
    """Empreinte du code de l'agent : un résultat ne vaut que pour sa version."""
    root = Path(judge.__file__).parents[1]
    files = sorted(f for d in ("agents", "search", "graph") for f in (root / d).glob("*.py"))
    return hashlib.sha256(b"".join(f.read_bytes() for f in files)).hexdigest()


def predict(row: dict, excluded: frozenset[str]) -> dict:
    path = _path(
        "result", row["claim"], row["date"], sorted(excluded), GEMINI_MODELS, code_version()
    )
    state = _read(path)
    if state is None:
        state = pipeline.invoke(
            {"text": row["claim"], "claim_date": row["date"], "excluded_domains": sorted(excluded)}
        )
        if state["evidence"] and all(e["sources"] for e in state["evidence"]):
            _write(path, state)
    sources = [s for e in state["evidence"] for s in e["sources"]]
    assert not [s["url"] for s in sources if is_excluded(s["url"], excluded)]
    return {
        "ClaimID": row["ClaimID"],
        "source": row["source"],
        "source_label": row["source_label"],
        "date": row["date"],
        "claim": row["claim"],
        "expected": row["expected"],
        "predicted": overall(state["verdicts"]),
        "n_claims": len(state["verdicts"]),
        "n_queries": sum(len(e["queries"]) for e in state["evidence"]),
        "n_sources": len(sources),
        "leak_suspects": " ".join(
            s["url"] for s in sources if LEAK.search(f"{s['url']} {s['title']} {s['content']}")
        ),
        "fact_check_sources": " ".join(
            sorted({s["url"] for s in sources if is_fact_check(s["url"], s["title"])})
        ),
        "sub_verdicts": " | ".join(
            f"{p['role']}:{p['verdict']}" if "role" in p else p["verdict"]
            for v in state["verdicts"]
            for p in v.get("parts", [v])
        ),
        "confidence": " | ".join(str(v["confidence"]) for v in state["verdicts"]),
        "explanation": " | ".join(v["explanation"] for v in state["verdicts"]),
        "citations": " ".join(c["url"] for v in state["verdicts"] for c in v["citations"]),
    }


def plot_matrix(matrix, path: Path, count: int) -> None:
    blues = LinearSegmentedColormap.from_list("blues", ["#f3f7fc", "#1c4f91"])
    fig, ax = plt.subplots(figsize=(6.4, 5.6), dpi=160)
    ax.imshow(matrix, cmap=blues, vmin=0, vmax=max(1, matrix.max()))
    for i, line in enumerate(matrix):
        for j, value in enumerate(line):
            dark = value > matrix.max() / 2
            ax.text(j, i, value, ha="center", va="center", fontsize=14,
                    color="white" if dark else "#1a1a1a")
    ax.set_xticks(range(4), NAMES)
    ax.set_yticks(range(4), NAMES)
    ax.set_xticks([x - 0.5 for x in range(1, 4)], minor=True)
    ax.set_yticks([y - 0.5 for y in range(1, 4)], minor=True)
    ax.grid(which="minor", color="white", linewidth=2)
    ax.tick_params(which="both", length=0)
    ax.spines[:].set_visible(False)
    ax.set_xlabel("Verdict de l'agent")
    ax.set_ylabel("Verdict AraFacts")
    ax.set_title(f"Matrice de confusion, échantillon équilibré (n = {count})")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def report(rows: list[dict], out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    with (out / "predictions.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    expected = [r["expected"] for r in rows]
    predicted = [r["predicted"] for r in rows]
    precision, recall, f1, support = precision_recall_fscore_support(
        expected, predicted, labels=LABELS, zero_division=0
    )
    # Une classe absente de l'échantillon n'entre pas dans la moyenne.
    present = [label for label in LABELS if label in expected]
    matrix = confusion_matrix(expected, predicted, labels=LABELS)
    metrics = {
        "n": len(rows),
        "f1_macro": f1_score(
            expected, predicted, labels=present, average="macro", zero_division=0
        ),
        "classes_du_f1_macro": present,
        "non_verifiable_predits": predicted.count("non_verifiable"),
        "accuracy_echantillon_equilibre": accuracy_score(expected, predicted),
        "par_classe": {
            label: {
                "precision": precision[i], "rappel": recall[i], "f1": f1[i],
                "n": int(support[i]),
            }
            for i, label in enumerate(LABELS)
        },
        "matrice_labels": LABELS,
        "matrice_confusion": matrix.tolist(),
        "sans_affirmation_extraite": sum(r["n_claims"] == 0 for r in rows),
        "avec_fuite_possible": sum(bool(r["leak_suspects"]) for r in rows),
        "requetes_recherche_prevues": sum(r["n_queries"] for r in rows),
        "avec_fact_check_tiers": sum(bool(r["fact_check_sources"]) for r in rows),
        "appels_de_cette_execution": dict(calls),
        "modeles": GEMINI_MODELS,
        "version_code": code_version()[:12],
        "domaines_exclus": EXCLUDED,
    }
    (out / "metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), "utf-8"
    )
    plot_matrix(matrix, out / "confusion_matrix.png", len(rows))
    print(json.dumps(metrics, ensure_ascii=False, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample")
    parser.add_argument("--out", type=Path, default=Path("/reports/eval"))
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    with open(args.sample, encoding="utf-8-sig", newline="") as f:
        sample = list(csv.DictReader(f))
    exclusions = load_exclusions({r["ClaimID"] for r in sample})
    install_cache()
    args.out.mkdir(parents=True, exist_ok=True)
    # Une ligne par recherche réellement envoyée, avec les moteurs qui ont répondu.
    log = logging.getLogger("app.search")
    log.setLevel(logging.INFO)
    log.addHandler(logging.FileHandler(args.out / "search_log.jsonl", encoding="utf-8"))

    stop = threading.Event()

    def run(row: dict) -> dict | None:
        if stop.is_set():
            return None
        start = time.monotonic()
        try:
            result = predict(row, exclusions[row["ClaimID"]])
        except (LLMError, SearchError) as exc:
            stop.set()
            print(f"ARRÊT sur {row['ClaimID']} : {exc}", flush=True)
            return None
        print(
            f"{row['ClaimID']} attendu={result['expected']} obtenu={result['predicted']} "
            f"({time.monotonic() - start:.0f} s)",
            flush=True,
        )
        return result

    with ThreadPoolExecutor(args.workers) as pool:
        results = list(pool.map(run, sample))
    done = [r for r in results if r]
    # Toute page de fact-checking rencontrée, retenue comme source ou non.
    used = {r["ClaimID"]: r["fact_check_sources"].split() for r in done}
    owner = {urls: claim_id for claim_id, urls in exclusions.items()}
    with (args.out / "fact_check_pages.jsonl").open("w", encoding="utf-8") as f:
        for (excluded, url), page in fact_checks.items():
            claim_id = owner[excluded]
            line = {"ClaimID": claim_id, "source_retenue": url in used.get(claim_id, []), **page}
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
    if len(done) < len(sample):
        # Des métriques partielles seraient trompeuses.
        raise SystemExit(f"{len(done)}/{len(sample)} traitées. Relancer pour reprendre.")
    report(done, args.out)


if __name__ == "__main__":
    main()
