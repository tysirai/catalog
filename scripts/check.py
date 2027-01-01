"""Check the catalog: every dataset card, benchmark, protocol and board specification loads and
agrees, and the lists of tasks and modalities are well formed.

    python scripts/check.py [FOLDER]

Exits with 1 and lists the problems. Needs the `tysirai` package.
"""

from __future__ import annotations

import csv
import gzip
import os
import re
import sys
from pathlib import Path

import yaml

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
os.environ["TYSIRAI_CATALOG"] = "file://" + root.as_posix()

import tysirai.packs.age  # noqa: E402,F401  (the tags of the packs)
import tysirai.packs.seg  # noqa: E402,F401
import tysirai.packs.str  # noqa: E402,F401
from tysirai.catalog.benchmarks import Benchmark  # noqa: E402
from tysirai.catalog.cards import earlier_cards, load_catalog  # noqa: E402
from tysirai.catalog.checks import copy_hash, load_checks, mark  # noqa: E402
from tysirai.catalog.evidence import load_evidence  # noqa: E402
from tysirai.catalog.groups import NotListed, groups_across_splits  # noqa: E402
from tysirai.catalog.names import load_names  # noqa: E402
from tysirai.catalog.protocols import dataset_entries, read_benchmark  # noqa: E402
from tysirai.catalog.tiers import Found  # noqa: E402
from tysirai.eval.protocol import Protocol, load_protocol  # noqa: E402
from tysirai.models.cards import CITATION_NEEDED  # noqa: E402
from tysirai.runs.leaderboard.spec import load_board  # noqa: E402

problems: list[str] = []
cards = load_catalog(root / "datasets")
earlier = earlier_cards(root / "datasets", cards)  # `datasets/<name>/v1/card.yaml`
versions = {(c.name, c.version): c for c in [*earlier, *cards.values()]}

# Test sets of published boards. A run records the hash of its whole card, and a board refuses runs
# with different hashes, so these are filled in with the next edition of their board (tysirai#783).
KNOWN_PLACEHOLDERS = {
    f"tysirai/{name}: {field}"
    for name in ("FG-NET", "IC03-STR", "SVTP-STR")
    for field in ("lineage.source", "acquire.source")
}


def placeholders(value: object, field: str = "") -> list[str]:
    """The fields of a loaded card that hold the placeholder, also those the card leaves out."""
    if isinstance(value, dict):
        return [f for k, v in value.items() for f in placeholders(v, f"{field}.{k}".lstrip("."))]
    if isinstance(value, list):
        return [f for i, v in enumerate(value) for f in placeholders(v, f"{field}[{i}]")]
    return [field] if isinstance(value, str) and CITATION_NEEDED in value else []


found = {
    f"{name}: {field}"
    for (name, _), c in versions.items()
    for field in placeholders(c.model_dump())
}
problems += [f"{f} is {CITATION_NEEDED}" for f in sorted(found - KNOWN_PLACEHOLDERS)]
problems += [
    f"{f} is filled in: remove it from KNOWN_PLACEHOLDERS"
    for f in sorted(KNOWN_PLACEHOLDERS - found)
    if f.partition(":")[0] in cards
]
try:
    names = load_names(root)
    problems += [f"names.yaml: {old} still has a card" for old in names.renamed if old in cards]
    current = {*names.renamed.values(), *names.same_samples, *names.derived_from}
    problems += [f"names.yaml: no card {name}" for name in sorted(current - set(cards))]
except ValueError as exc:
    problems.append(str(exc))
benchmarks = sorted((root / "benchmarks").glob("*/*.yaml"))
for path in benchmarks:
    try:
        head = yaml.safe_load(path.read_text("utf-8"))
        if head.get("benchmark") == "benchmark/2":  # by the codes of the list of its card
            name, _, version = head["dataset"].partition("@")
            card = versions.get((name, version))
            if card is None:
                problems.append(f"{path.relative_to(root)}: no card {head['dataset']}")
                continue
            ref = f"{head['name']}@{head['version']}"
            parts = read_benchmark(Found(card, root / "datasets", True), ref)[1]
            known = frozenset().union(*card.listed.splits.values())
            if unknown := frozenset().union(*parts.values()) - known:
                problems.append(f"{path.relative_to(root)}: {len(unknown)} codes not in {name}")
            continue
        benchmark = Benchmark.load(path)
        name, _, version = benchmark.dataset.partition("@")
        card = versions.get((name, version))
        if card is None:
            problems.append(f"{path.relative_to(root)}: no card {benchmark.dataset}")
            continue
        for fold in benchmark.folds:
            for part_name, part in fold.parts.items():
                if part.official is None:
                    benchmark.file_ids(part)  # checks the file, its SHA-256 and its size
                elif part.official not in card.splits:
                    problems.append(f"{path.relative_to(root)}: {name} has no split {part.official}")
                elif card.splits[part.official].size != part.size:
                    problems.append(f"{path.relative_to(root)}: {part_name} is not of size {part.size}")
    except Exception as exc:
        problems.append(f"{path.relative_to(root)}: {exc}")
for path in sorted((root / "protocols").glob("*/*.yaml")):
    try:
        protocol = Protocol.load(path)
        problems += [f"{path.relative_to(root)}: {p}" for p in protocol.check_datasets()]
    except Exception as exc:
        problems.append(f"{path.relative_to(root)}: {exc}")
beside = 0
for name, card in cards.items():  # the files beside a card of the format 3
    if card.files is None:
        continue
    for files in (card.listed, *card.alternative_lists.values()):
        try:
            _ = files.files  # a catalog is read without the lists, so they are checked here
        except Exception as exc:
            problems.append(str(exc))
    try:
        entries = dataset_entries(Found(card, root / "datasets", True))[0]
        beside += len(entries)
    except Exception as exc:
        problems.append(f"{name}: protocols.yaml: {exc}")
        entries = {}
    for entry in entries:
        try:
            protocol = load_protocol(f"{name}/{entry}", [root / "datasets"])
            problems += [f"{name}/{entry}: {p}" for p in protocol.check_datasets()]
        except Exception as exc:
            problems.append(f"{name}/{entry}: {exc}")
    copies = root / "datasets" / card.short_name / "copies.tsv.gz"
    if copies.is_file():
        with gzip.open(copies, "rt", encoding="utf-8", newline="") as lines:
            codes = {row["code"] for row in csv.DictReader(lines, delimiter="\t")}
        if unknown := codes - frozenset().union(*card.listed.splits.values()):
            problems.append(f"{name}: copies.tsv.gz: {len(unknown)} codes not in the list")
for path in sorted((root / "boards").glob("*.yaml")):
    try:
        # Boards of TysirAI rank published TysirAI models only (tysirai#1162).
        if getattr(load_board(path), "outside", None):
            raise ValueError("outside: models of other libraries are not on a board of this catalog")
    except Exception as exc:
        problems.append(f"{path.relative_to(root)}: {exc}")
evidence: dict = {}
try:
    evidence = load_evidence(root)
except ValueError as exc:
    problems += str(exc).splitlines()
checks: dict = {}
checks_read = True
try:
    checks = load_checks(root)
except ValueError as exc:
    checks_read = False
    problems += str(exc).splitlines()


def listed(file: str, key: str, required: tuple[str, ...]) -> list[dict]:
    """The entries of tasks.yaml or modalities.yaml, with the problems of their names and fields."""
    entries = yaml.safe_load((root / file).read_text("utf-8"))[key]
    names = [e.get("name") for e in entries]
    for e in entries:
        name = e.get("name")
        if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name):
            problems.append(f"{file}: the name {name!r} is not in lowercase with hyphens")
        elif names.count(name) > 1:
            problems.append(f"{file}: {name} is listed more than once")
        missing = [field for field in required if e.get(field) in (None, "", [])]
        problems.extend(f"{file}: {name} has no {field}" for field in missing)
    return entries


modalities = listed("modalities.yaml", "modalities", ("title", "definition"))
axes = {m.get("name"): m.get("axes") for m in modalities}
for m in modalities:
    if not isinstance(m.get("axes"), list):
        problems.append(f"modalities.yaml: {m.get('name')} has no list of axes")
    if "parent" in m and (m["parent"] == m.get("name") or axes.get(m["parent"]) != m.get("axes")):
        problems.append(f"modalities.yaml: {m.get('name')}: not the axes of a listed parent")
tasks = listed("tasks.yaml", "tasks", ("title", "domain", "definition", "input_modality"))
task_names = {t.get("name") for t in tasks}
for t in tasks:
    for unknown in sorted(set(t.get("input_modality") or []) - set(axes)):
        problems.append(f"tasks.yaml: {t.get('name')}: the modality {unknown} is not listed")
    for other in t.get("excludes", []):
        if other not in task_names or other == t.get("name"):
            problems.append(f"tasks.yaml: {t.get('name')}: {other} is not another listed task")
protocols = len(list((root / "protocols").glob("*/*.yaml")))
print(
    f"{len(cards)} cards, {len(earlier)} earlier versions, {len(benchmarks)} benchmarks, {protocols + beside} protocols, "
    f"{len(tasks)} tasks, {len(modalities)} modalities, {len(evidence)} evidence files"
)
for card, file in checks.values():
    print(f"{card.name}@{card.version}: {mark(card, file)}")
    for c in file.checks:
        if c.copy_sha256 != copy_hash(card, c.variant):
            print(f"{card.name}@{card.version}: the check of {c.variant} is out of date")
if checks_read:
    checked = {(card.name, card.version) for card, _ in checks.values()}
    without = sum((card.name, card.version) not in checked for card in cards.values())
    print(f"{without} datasets have no check.yaml")
# One person or patient in two splits: reported, no problem of the catalog. Numbers only, since a
# group can have the name of a person.
not_compared: dict[str, list[str]] = {}
for card in cards.values():
    try:
        pairs = groups_across_splits(card)
    except NotListed as exc:
        not_compared.setdefault(str(exc), []).append(card.short_name)
        continue
    found = [pair for pair in pairs if pair.groups]
    unit = card.cluster.unit
    print(f"{card.name}@{card.version}: groups ({unit}) in both splits for {len(found)} of {len(pairs)} pairs of splits")
    for pair in found:
        print(
            f"  {pair.one}, {pair.two}: {len(pair.groups)} groups, "
            f"{len(pair.rows)} of the {card.splits[pair.two].size} samples of {pair.two}"
        )
for reason, names in not_compared.items():
    print(f"groups not checked, {reason}: {', '.join(names)}")
for p in problems:
    print(p)
sys.exit(1 if problems else 0)
