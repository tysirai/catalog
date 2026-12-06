"""Check the catalog: every dataset card, protocol and board specification loads and agrees.

    python scripts/check.py [FOLDER]

Exits with 1 and lists the problems. Needs the `tysirai` package.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
os.environ["TYSIRAI_CATALOG"] = "file://" + root.as_posix()

import tysirai.packs.age  # noqa: E402,F401  (the tags of the packs)
import tysirai.packs.str  # noqa: E402,F401
from tysirai.catalog.cards import load_catalog  # noqa: E402
from tysirai.eval.protocol import Protocol  # noqa: E402
from tysirai.runs.leaderboard.spec import load_board  # noqa: E402

problems: list[str] = []
cards = load_catalog(root / "datasets")
for path in sorted((root / "protocols").glob("*/*.yaml")):
    try:
        protocol = Protocol.load(path)
        problems += [f"{path.relative_to(root)}: {p}" for p in protocol.check_datasets()]
    except Exception as exc:
        problems.append(f"{path.relative_to(root)}: {exc}")
for path in sorted((root / "boards").glob("*.yaml")):
    try:
        load_board(path)
    except Exception as exc:
        problems.append(f"{path.relative_to(root)}: {exc}")
print(f"{len(cards)} cards, {len(list((root / 'protocols').glob('*/*.yaml')))} protocols")
for p in problems:
    print(p)
sys.exit(1 if problems else 0)
