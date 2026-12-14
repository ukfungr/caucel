"""Load the LongMemEval_S benchmark as memory records, one user per question.

Each question comes with its own long chat history. We treat each history as a different user,
which gives us a realistic multi-user memory store.

The data (about 280 MB, MIT license) is downloaded once into data/longmemeval/ and never committed.
Source: https://github.com/xiaowu0162/LongMemEval
"""

from __future__ import annotations

import json
import shutil
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

DATA_URL = (
    "https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned"
    "/resolve/main/longmemeval_s_cleaned.json"
)
DATA_FILE = (
    Path(__file__).resolve().parents[2] / "data" / "longmemeval" / "longmemeval_s_cleaned.json"
)


@dataclass(frozen=True)
class MemoryRecord:
    """One thing a user said in a past chat."""

    user_id: str
    session_id: str
    created_at: datetime
    content: str


@dataclass(frozen=True)
class Question:
    """A question, the user's past messages, and the sessions that hold the answer."""

    user_id: str
    kind: str
    text: str
    answer: str
    answer_session_ids: frozenset[str]
    memories: list[MemoryRecord]


def download(path: Path = DATA_FILE) -> Path:
    """Download the dataset unless it's already there."""
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(
        ".partial"
    )  # so an interrupted download isn't mistaken for a full one
    print(f"Downloading LongMemEval_S to {path} (about 280 MB, only once)...")
    with urllib.request.urlopen(DATA_URL) as response, partial.open("wb") as file:
        shutil.copyfileobj(response, file)
    partial.rename(path)
    return path


def load_questions(count: int | None = None, path: Path | None = None) -> list[Question]:
    """Load `count` questions spread evenly over the dataset, or all 500 if `count` is None."""
    raw: list[dict[str, Any]] = json.loads((path or download()).read_text(encoding="utf-8"))
    if count is not None and count < len(raw):
        # The file is grouped by question type, so taking the first N would give only one type.
        raw = [raw[i * len(raw) // count] for i in range(count)]
    return [_parse_question(item) for item in raw]


def _parse_question(item: dict[str, Any]) -> Question:
    user_id = item["question_id"]
    sessions = zip(
        item["haystack_session_ids"], item["haystack_dates"], item["haystack_sessions"], strict=True
    )
    return Question(
        user_id=user_id,
        kind=item["question_type"],
        text=item["question"],
        answer=str(item["answer"]),
        answer_session_ids=frozenset(item["answer_session_ids"]),
        memories=[
            MemoryRecord(user_id, session_id, _parse_date(date), turn["content"])
            for session_id, date, turns in sessions
            for turn in turns
            if turn["role"] == "user" and turn["content"].strip()
        ],
    )


def _parse_date(text: str) -> datetime:
    return datetime.strptime(text, "%Y/%m/%d (%a) %H:%M")  # e.g. "2023/05/20 (Sat) 02:21"
