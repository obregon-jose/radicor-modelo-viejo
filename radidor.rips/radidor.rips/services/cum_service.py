"""Servicios para manejo de CUMs y normalización masiva."""
from typing import Dict, Any, Tuple, List, Set
from core.vaccine_dict import cum_canonical, cum_with_zero, VaccineDict
from services.cum_normalizer import clean_cum_value, normalize_cum_by_standard


def normalize_all_cums(data: Dict[str, Any], use_zero: bool, vaccine_dict: VaccineDict) -> Tuple[int, int, List[str]]:
    """
    Recorre todos los medicamentos y normaliza codTecnologiaSalud al estándar elegido.
    Primero aplica limpieza básica (espacios, ceros en parte principal, guiones)
    y luego formato según estándar seleccionado.
    Devuelve (total_revisados, total_cambiados, lista_de_cambios).
    """
    revisados = 0
    cambiados = 0
    log: List[str] = []

    for u in data.get("usuarios", []):
        doc = str(u.get("numDocumentoIdentificacion", ""))
        meds = u.get("servicios", {}).get("medicamentos", [])
        for m in meds:
            raw = str(m.get("codTecnologiaSalud") or "").strip()
            if not raw:
                continue
            revisados += 1

            # PASO 1: Limpieza básica (espacios, ceros en parte principal, guiones)
            cleaned = clean_cum_value(raw)

            # PASO 2: Buscar en diccionario (usando la versión limpia)
            if vaccine_dict and vaccine_dict.loaded():
                entry = vaccine_dict.find_by_cum(cleaned)
                if entry is None:
                    log.append(f"  [SKIP] doc={doc} CUM='{raw}' → no encontrado en diccionario")
                    continue
                # Usar el CUM del diccionario como referencia
                ref_cum = str(entry["cum"])
            else:
                ref_cum = cleaned

            # PASO 3: Aplicar estándar seleccionado a la referencia
            if use_zero:
                target = cum_with_zero(ref_cum)
            else:
                target = cum_canonical(ref_cum)
                
            if target is None:
                log.append(f"  [ERROR] doc={doc} CUM='{raw}' → no se pudo normalizar")
                continue

            # PASO 4: Comparar con el valor actual
            if raw != target:
                old = raw
                m["codTecnologiaSalud"] = target
                cambiados += 1
                log.append(f"  [OK] doc={doc} '{old}' → '{target}' (limpio: '{cleaned}')")

    return revisados, cambiados, log


def get_bad_cum_set(data: Dict[str, Any], vaccine_dict: VaccineDict, use_zero: bool) -> Set[str]:
    """
    Devuelve el conjunto de numDocumentoIdentificacion de usuarios
    que tienen AL MENOS un medicamento con CUM ausente, no encontrado
    en el diccionario, o con formato incorrecto respecto al estándar.
    """
    if not vaccine_dict or not vaccine_dict.loaded():
        return set()
    bad: set = set()
    for u in data.get("usuarios", []):
        doc = str(u.get("numDocumentoIdentificacion") or "").strip()
        for m in u.get("servicios", {}).get("medicamentos", []):
            raw = str(m.get("codTecnologiaSalud") or "").strip()
            if not raw:
                bad.add(doc)
                break
            
            # Limpiar el CUM primero
            cleaned = clean_cum_value(raw)
            
            entry = vaccine_dict.find_by_cum(cleaned)
            if entry is None:
                bad.add(doc)
                break
                
            # Obtener el formato esperado según estándar
            if use_zero:
                expected = cum_with_zero(str(entry["cum"]))
                current = cum_with_zero(cleaned)
            else:
                expected = cum_canonical(str(entry["cum"]))
                current = cum_canonical(cleaned)
                
            if expected != current:
                bad.add(doc)
                break
    return bad


def get_cum_status_for_user(user: Dict[str, Any], vaccine_dict: VaccineDict, use_zero: bool) -> str:
    """Devuelve resumen del estado CUM para un usuario."""
    if not vaccine_dict or not vaccine_dict.loaded():
        return ""
    meds = user.get("servicios", {}).get("medicamentos", [])
    if not meds:
        return "sin meds"
    ok = 0
    warn = 0
    missing = 0
    format_issues = 0
    for m in meds:
        raw = str(m.get("codTecnologiaSalud") or "").strip()
        if not raw:
            missing += 1
            continue
        
        # Verificar problemas de formato (espacios, etc.)
        cleaned = clean_cum_value(raw)
        if raw != cleaned:
            format_issues += 1
        
        entry = vaccine_dict.find_by_cum(cleaned)
        if entry is None:
            missing += 1
        else:
            # Verificar si cumple con el estándar seleccionado
            if use_zero:
                expected = cum_with_zero(str(entry["cum"]))
                current = cum_with_zero(cleaned)
            else:
                expected = cum_canonical(str(entry["cum"]))
                current = cum_canonical(cleaned)
                
            if expected == current:
                ok += 1
            else:
                warn += 1
                
    parts = []
    if format_issues:
        parts.append(f"!{format_issues} sucio")
    if warn:
        parts.append(f"≈{warn} std")
    if missing:
        parts.append(f"✗{missing} no dict")
    return " ".join(parts)


def clean_all_cum_formats(data: Dict[str, Any], use_zero: bool) -> Tuple[int, List[str]]:
    """
    Aplica limpieza básica a todos los CUMs y luego el estándar seleccionado.
    Retorna (cantidad de cambios, lista de cambios).
    """
    from services.cum_normalizer import apply_cum_normalization_to_data
    cambios = apply_cum_normalization_to_data(data, use_zero)
    return cambios, []  # Lista vacía por compatibilidad