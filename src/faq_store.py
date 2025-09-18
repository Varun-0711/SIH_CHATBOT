import json
from typing import List, Dict, Any

import pandas as pd


class FAQStore:
    """Manages loading and providing access to FAQ entries.

    Each FAQ record has keys: question, answer, tags (optional list of str)
    """

    def __init__(self):
        self._faqs: List[Dict[str, Any]] = []

    def load_from_json(self, path: str) -> None:
        with open(path, "r", encoding="utf-8") as f:
            records = json.load(f)
        self.load_from_records(records)

    def load_from_csv(self, path: str) -> None:
        df = pd.read_csv(path)
        self.load_from_dataframe(df)

    def load_from_records(self, records: List[Dict[str, Any]]) -> None:
        self._faqs = [self._normalize_record(r) for r in records if r]

    def load_from_dataframe(self, df: pd.DataFrame) -> None:
        records = df.to_dict(orient="records")
        self.load_from_records(records)

    def get_all(self) -> List[Dict[str, Any]]:
        return list(self._faqs)

    @staticmethod
    def _normalize_record(record: Dict[str, Any]) -> Dict[str, Any]:
        question = str(record.get("question", "")).strip()
        answer = str(record.get("answer", "")).strip()
        tags_raw = record.get("tags", [])

        # Merge any extra columns into the answer so downstream models see all details.
        # Skip known keys to avoid duplication.
        known_keys = {"question", "answer", "tags"}
        extra_parts = []
        for key, value in record.items():
            if key in known_keys:
                continue
            text = str(value).strip()
            if text and text.lower() not in ("nan", "none", "null"):
                extra_parts.append(f"{key}: {text}")
        if extra_parts:
            merged_extra = "\n".join(extra_parts)
            answer = (answer + "\n" + merged_extra).strip() if answer else merged_extra
        if isinstance(tags_raw, str):
            # Allow CSV style semicolon separated tags
            tags = [t.strip() for t in tags_raw.split(";") if t.strip()]
        elif isinstance(tags_raw, list):
            tags = [str(t).strip() for t in tags_raw if str(t).strip()]
        else:
            tags = []
        return {"question": question, "answer": answer, "tags": tags}
