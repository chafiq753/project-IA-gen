"""Tire d'AraFacts (version 2024) un jeu de test et deux jeux de développement.

Les trois sont disjoints. Graine 42 : dans chaque classe, la liste mélangée sert
au test par le début et au premier jeu de développement par la fin. Graine 43 :
second jeu de développement, tiré dans le reste, pour repérer un sur-ajustement.
Une entrée de rejected_claims.csv (non-affirmation ou label discutable) est
remplacée par la suivante de la même classe. Verify-sy est exclu partout.
"""
import argparse
import csv
import random
from pathlib import Path

SOURCE = "/data/raw/arafacts/Dataset/AraFacts 2/AraFacts 2.csv"
REJECTED = Path(__file__).parent / "rejected_claims.csv"
OUTPUT = Path("/data/processed")
SEED = 42
SEED_DEV2 = 43
CLASSES = {
    "faux": ["زائف", "خطأ", "خطا", "غير صحيح", "fake", "خرافة", "احتيال", "deceptive"],
    "trompeur": [
        "مضلل", "misleading", "misleading-title", "partially-fake", "missing-content",
        "إثارة", "خارج السياق", "سياق مضلل", "سياق مضللل", "سياق ناقص", "سياق مختلف",
        "سياق مجترأ", "مختلط", "خطأ جزئيا", "زائف جزئيا", "انتقائي", "مجتزأ",
        "معلومات علمية ناقصة", "صحيح جزئياً", "غير دقيق",
    ],
    "vrai": ["صحيح", "correct", "حقيقة"],
    "non_verifiable": ["مشكوك فيه"],
}
TEST = {"faux": 27, "trompeur": 27, "vrai": 26, "non_verifiable": 20}
# Aucun « non_verifiable » : hors Verify-sy, il n'en existe que 20, tous au test.
DEV = {"faux": 5, "trompeur": 5, "vrai": 5}
# Déjà vues pendant la mise au point. MIS_368 l'a été aussi, mais reste dans le
# test : sa classe ne compte que 20 affirmations.
SEEN = {"MIS_1159", "FAT_1255", "MIS_6332", "AFP_3489"}
FIELDS = ["ClaimID", "claim", "date", "source", "source_label", "expected", "source_url"]


def load_pools() -> dict[str, list[dict]]:
    label_class = {label: name for name, labels in CLASSES.items() for label in labels}
    pools: dict[str, list[dict]] = {name: [] for name in CLASSES}
    csv.field_size_limit(10**9)
    with open(SOURCE, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["claim_type"] != "0" or row["ClaimID"] in SEEN:
                continue
            row["date"] = row["date"][:10]
            label = row["source_label"].strip()
            if row["source"] != "Verify-sy" and label in label_class:
                name = label_class[label]
                pools[name].append({**row, "expected": name})
    rng = random.Random(SEED)
    for pool in pools.values():
        pool.sort(key=lambda r: r["ClaimID"])
        rng.shuffle(pool)
    return pools


def draw(pool: list[dict], size: int, rejected: set[str]) -> tuple[list[dict], int]:
    """Prend les premières entrées valides ; compte les remplacements effectifs."""
    kept, replaced = [], 0
    for row in pool:
        if len(kept) == size:
            break
        if row["ClaimID"] in rejected:
            replaced += 1
        else:
            kept.append(row)
    return kept, replaced


def save(name: str, rows: list[dict]) -> None:
    random.Random(SEED).shuffle(rows)
    with open(OUTPUT / name, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review", action="store_true",
                        help="affiche les candidats sans leur label, avec réserves")
    args = parser.parse_args()
    rejected = set()
    if REJECTED.exists():
        with REJECTED.open(encoding="utf-8", newline="") as f:
            rejected = {row["ClaimID"] for row in csv.DictReader(f)}
    pools = load_pools()

    reserve = 4 if args.review else 0
    sets: dict[str, list[dict]] = {"test": [], "dev": [], "dev2": []}

    def add(target: str, name: str, pool: list[dict], size: int) -> None:
        rows, replaced = draw(pool, size, rejected)
        print(f"{target} {name} : {len(rows)} sur {len(pool)}, {replaced} remplacement(s)")
        sets[target] += rows

    for name, pool in pools.items():
        add("test", name, pool, TEST[name])
        if name in DEV:
            add("dev", name, pool[::-1], DEV[name] + reserve)
    # La réserve affichée à la relecture ne doit pas décaler le second tirage.
    taken = {r["ClaimID"] for r in sets["test"]}
    for name in DEV:
        taken |= {r["ClaimID"] for r in draw(pools[name][::-1], DEV[name], rejected)[0]}
    rng = random.Random(SEED_DEV2)
    for name in DEV:
        rest = sorted((r for r in pools[name] if r["ClaimID"] not in taken),
                      key=lambda r: r["ClaimID"])
        rng.shuffle(rest)
        add("dev2", name, rest, DEV[name] + reserve)

    ids = [r["ClaimID"] for rows in sets.values() for r in rows]
    if not args.review:
        assert len(ids) == len(set(ids)), "les jeux se recouvrent"
    assert not [i for i in ids if i.startswith("VER_")], "Verify-sy doit être exclu"
    if args.review:
        for title in ("dev", "dev2"):
            print(f"== {title}")
            for row in sorted(sets[title], key=lambda r: r["ClaimID"]):
                print(row["ClaimID"], "|", row["date"], "|", " ".join(row["claim"].split()))
        return
    save("eval_arafacts_100.csv", sets["test"])
    save("dev_arafacts_15.csv", sets["dev"])
    save("dev2_arafacts_15.csv", sets["dev2"])


if __name__ == "__main__":
    main()
