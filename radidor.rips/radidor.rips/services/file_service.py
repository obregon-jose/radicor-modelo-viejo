"""Servicios para carga/guardado de archivos JSON."""
import json
import os
from typing import Optional, Dict, Any, Tuple
from threading import Lock

from core.utils import compact_json_dump


class FileService:
    """Maneja operaciones de archivos JSON."""

    def __init__(self):
        self._save_lock = Lock()

    def load_json(self, path: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """
        Carga un archivo JSON.
        Returns: (data, error_message)
        """
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data, None
        except Exception as e:
            return None, str(e)

    def save_json(self, path: str, data: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """
        Guarda datos en un archivo JSON.
        Returns: (success, error_message)
        """
        try:
            snapshot = json.loads(compact_json_dump(data))
        except Exception:
            snapshot = data

        try:
            with self._save_lock:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(compact_json_dump(snapshot))
            return True, None
        except Exception as e:
            return False, str(e)

    def get_file_basename(self, path: str) -> str:
        """Devuelve el nombre base del archivo."""
        return os.path.basename(path)