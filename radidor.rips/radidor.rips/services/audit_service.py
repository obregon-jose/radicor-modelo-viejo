"""Servicios de auditoría e historial."""
from typing import Dict, List, Any, Optional
from threading import Lock
import json

from core.utils import compact_json_dump
from config.constants import HISTORY_LIMIT


class AuditService:
    """Maneja historial de cambios y auditoría."""

    def __init__(self):
        self._history: List[str] = []
        self._history_lock = Lock()
        self._in_memory_audit: Dict[str, List[Dict[str, Any]]] = {}
        self._change_counter: int = 0

    def push_history(self, data: Dict[str, Any]) -> bool:
        """Guarda un snapshot en el historial."""
        try:
            snap = compact_json_dump(data)
        except Exception:
            try:
                snap = json.dumps(data, default=str)
            except Exception:
                return False

        with self._history_lock:
            if self._history and self._history[-1] == snap:
                return False
            self._history.append(snap)
            if len(self._history) > HISTORY_LIMIT:
                self._history.pop(0)
        return True

    def pop_history(self) -> Optional[Dict[str, Any]]:
        """Recupera el último snapshot del historial."""
        with self._history_lock:
            if not self._history:
                return None
            last_snap = self._history.pop()
        try:
            return json.loads(last_snap)
        except Exception:
            return None

    def clear_history(self):
        """Limpia el historial."""
        with self._history_lock:
            self._history.clear()

    def make_change_code(self, user_id: str, field: str) -> str:
        """Genera un código único para un cambio."""
        self._change_counter += 1
        return f"CHG-{user_id}-{field}-{self._change_counter:04d}"

    def record_audit(self, user_id: str, code: str, field: str, old_val: Any, new_val: Any):
        """Registra un cambio en la auditoría."""
        entry = {"code": code, "field": field, "old": old_val, "new": new_val}
        self._in_memory_audit.setdefault(str(user_id), []).append(entry)