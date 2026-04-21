from __future__ import annotations

import json
from threading import Lock
from typing import Optional

from ..core.config import RESULT_STORE_PATH, RUNTIME_DIR


class FileBackedResultStore:
    def __init__(self) -> None:
        self._lock = Lock()
        self._results: dict[str, dict[str, object]] = {}
        self._order: list[str] = []
        self._load()

    def _load(self) -> None:
        RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
        if not RESULT_STORE_PATH.exists():
            return

        try:
            payload = json.loads(RESULT_STORE_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return

        results = payload.get("results", {})
        order = payload.get("order", [])
        if isinstance(results, dict):
            self._results = {
                str(task_id): value
                for task_id, value in results.items()
                if isinstance(value, dict)
            }
        if isinstance(order, list):
            self._order = [str(task_id) for task_id in order if str(task_id) in self._results]

        for task_id in self._results:
            if task_id not in self._order:
                self._order.append(task_id)

    def _flush(self) -> None:
        RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
        payload = {
            "order": self._order,
            "results": self._results,
        }
        RESULT_STORE_PATH.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def save(self, task_id: str, payload: dict[str, object]) -> None:
        with self._lock:
            self._results[task_id] = payload
            if task_id in self._order:
                self._order.remove(task_id)
            self._order.insert(0, task_id)
            self._flush()

    def get(self, task_id: str) -> Optional[dict[str, object]]:
        with self._lock:
            return self._results.get(task_id)

    def delete(self, task_id: str) -> bool:
        with self._lock:
            if task_id not in self._results:
                return False
            self._results.pop(task_id, None)
            if task_id in self._order:
                self._order.remove(task_id)
            self._flush()
            return True

    def list(self) -> list[dict[str, object]]:
        with self._lock:
            return [self._results[task_id] for task_id in self._order if task_id in self._results]


result_store = FileBackedResultStore()
