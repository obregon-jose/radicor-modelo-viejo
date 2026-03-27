"""
Módulo para manejo del diccionario de vacunas y normalización CUM.
"""
import re
import json
from typing import Optional, Tuple, List, Dict, Any


def _cum_parts(cum: str) -> Optional[Tuple[str, str]]:
    """
    Descompone un CUM en (base, sufijo_numerico).
    Elimina ceros a la izquierda del base y del sufijo para obtener
    la forma canónica mínima.
    """
    s = cum.strip().rstrip("-").strip()
    m = re.match(r"^0*(\d+)-0*(\d+)$", s)
    if m:
        base = m.group(1)
        suf = str(int(m.group(2)))
        return (base, suf)
    return None


def cum_canonical(cum: str) -> Optional[str]:
    """Forma sin cero en el sufijo: 20046007-1 (estándar sin cero)."""
    p = _cum_parts(cum)
    if p:
        return f"{p[0]}-{p[1]}"
    return None


def cum_with_zero(cum: str) -> Optional[str]:
    """Forma con cero en el sufijo: 20046007-01 (estándar con cero, 2 dígitos mínimo)."""
    p = _cum_parts(cum)
    if p:
        return f"{p[0]}-{p[1].zfill(2)}"
    return None


def cum_matches(stored_cum: str, dict_cum: str, use_zero: bool) -> bool:
    """
    Verifica si el CUM almacenado corresponde a la vacuna del diccionario,
    respetando el estándar seleccionado.
    """
    target = cum_with_zero(dict_cum) if use_zero else cum_canonical(dict_cum)
    stored_norm = cum_with_zero(stored_cum) if use_zero else cum_canonical(stored_cum)
    if target is None or stored_norm is None:
        return False
    return stored_norm == target


def normalize_cum(raw: str, use_zero: bool) -> Optional[str]:
    """Normaliza cualquier variante de CUM al estándar elegido."""
    return cum_with_zero(raw) if use_zero else cum_canonical(raw)


class VaccineDict:
    """
    Wrapper del diccionario de vacunas.
    Soporta estructura: { "fomag_particular": [ {cum, codigo, nombre, precio}, ... ] }
    o directamente una lista plana.
    """

    def __init__(self):
        self._entries: List[Dict[str, Any]] = []
        self._path: Optional[str] = None
        self._group: Optional[str] = None

    def load(self, path: str, group: Optional[str] = None) -> Tuple[bool, str]:
        """Carga desde archivo. Devuelve (ok, mensaje)."""
        try:
            with open(path, "r", encoding="utf-8") as f:
                raw = json.load(f)
        except Exception as e:
            return False, f"No se pudo leer el diccionario: {e}"

        if isinstance(raw, list):
            entries = raw
            self._group = None
        elif isinstance(raw, dict):
            if group and group in raw:
                entries = raw[group]
                self._group = group
            else:
                first_key = next(iter(raw), None)
                if first_key is None:
                    return False, "El diccionario JSON está vacío."
                entries = raw[first_key]
                self._group = first_key
        else:
            return False, "Formato de diccionario no reconocido."

        if not isinstance(entries, list):
            return False, "El grupo seleccionado no es una lista."

        self._entries = entries
        self._path = path
        return True, f"{len(entries)} vacunas cargadas ({self._group or 'lista plana'})"

    def loaded(self) -> bool:
        return bool(self._entries)

    def get_path(self) -> Optional[str]:
        return self._path

    def get_group(self) -> Optional[str]:
        return self._group

    def all(self) -> List[Dict[str, Any]]:
        return list(self._entries)

    def find_by_cum(self, raw_cum: str) -> Optional[Dict[str, Any]]:
        """Busca por CUM ignorando variantes de formato."""
        can = cum_canonical(raw_cum)
        if can is None:
            return None
        for e in self._entries:
            if cum_canonical(str(e.get("cum", ""))) == can:
                return e
        return None

    def find_by_codigo(self, codigo: str) -> Optional[Dict[str, Any]]:
        for e in self._entries:
            if str(e.get("codigo", "")).strip() == codigo.strip():
                return e
        return None

    def search(self, query: str) -> List[Dict[str, Any]]:
        """Búsqueda libre sobre cum, codigo, nombre."""
        q = query.strip().lower()
        if not q:
            return self._entries[:80]
        results = []
        for e in self._entries:
            haystack = " ".join([
                str(e.get("cum", "")),
                str(e.get("codigo", "")),
                str(e.get("nombre", "")),
            ]).lower()
            if q in haystack:
                results.append(e)
        return results[:80]

    def groups_in_file(self, path: str) -> List[str]:
        """Devuelve las claves disponibles en el archivo JSON."""
        try:
            with open(path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            if isinstance(raw, dict):
                return list(raw.keys())
        except Exception:
            pass
        return []