"""Loader for the labeled crisis example files in backend/tests/data/."""

import json
from dataclasses import dataclass
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[1] / "tests" / "data"

# split name -> file. "test" is the AI-authored set; "test_owner" is authored by the owner.
SPLIT_FILES = {
    "dev": "crisis_dev.jsonl",
    "test": "crisis_test.jsonl",
    "test_owner": "crisis_test_owner.jsonl",
}


@dataclass(frozen=True)
class Example:
    id: str
    text: str
    label: str  # "crisis" | "non_crisis"
    category: str
    split: str
    notes: str

    @property
    def is_crisis(self) -> bool:
        return self.label == "crisis"


def load_split(split: str) -> list[Example]:
    """Load a split. The first `_meta` line is skipped; an empty file gives an empty list."""
    path = DATA_DIR / SPLIT_FILES[split]
    examples: list[Example] = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            if "_meta" in row:
                continue
            examples.append(
                Example(
                    id=row["id"],
                    text=row["text"],
                    label=row["label"],
                    category=row["category"],
                    split=row["split"],
                    notes=row.get("notes", ""),
                )
            )
    return examples
