"""
Servicio de normalización de códigos CUM.
Elimina automáticamente espacios, ceros a la izquierda y guiones al final,
PERO respeta el estándar seleccionado (con cero o sin cero) para el formato final.
"""
import re
from typing import Optional, Tuple


def clean_cum_value(raw_value: str) -> str:
    """
    Limpia un código CUM eliminando:
    - Espacios en blanco al inicio/final
    - Espacios internos
    - Ceros a la izquierda en la parte numérica principal
    - Guiones al final
    
    NO aplica formato con/sin cero, solo limpia.
    
    Ejemplos:
        "20018959 - 03-"      -> "20018959-03"
        "20018959 - 03"       -> "20018959-03"
        "020018959-03"        -> "20018959-03"
        "20018959-03"         -> "20018959-03"
        "  20018959-03  "     -> "20018959-03"
        "20018959-03-"        -> "20018959-03"
    """
    if not raw_value or not isinstance(raw_value, str):
        return raw_value
    
    # Eliminar espacios al inicio y final
    cleaned = raw_value.strip()
    
    # Eliminar todos los espacios internos
    cleaned = re.sub(r'\s+', '', cleaned)
    
    # Eliminar guiones al final
    cleaned = cleaned.rstrip('-')
    
    # Buscar patrón CUM: números, guión, números
    # Eliminar ceros a la izquierda SOLO de la parte principal
    match = re.match(r'^0*(\d+)-(.+)$', cleaned)
    if match:
        main_part = match.group(1)  # Ya sin ceros a la izquierda
        suffix = match.group(2)      # Mantener sufijo como está (puede tener ceros)
        return f"{main_part}-{suffix}"
    
    return cleaned


def normalize_cum_by_standard(cleaned_value: str, use_zero: bool) -> str:
    """
    Aplica el estándar seleccionado a un CUM ya limpio.
    - use_zero=True  → formato con cero: 20018959-03
    - use_zero=False → formato sin cero: 20018959-3
    """
    if not cleaned_value or not isinstance(cleaned_value, str):
        return cleaned_value
    
    match = re.match(r'^(\d+)-(\d+)$', cleaned_value)
    if match:
        main_part = match.group(1)
        suffix = match.group(2)
        
        if use_zero:
            # Con cero: sufijo de al menos 2 dígitos
            return f"{main_part}-{suffix.zfill(2)}"
        else:
            # Sin cero: sufijo sin ceros a la izquierda
            return f"{main_part}-{str(int(suffix))}"
    
    return cleaned_value


def apply_cum_normalization_to_data(data: dict, use_zero: bool) -> int:
    """
    Aplica limpieza y normalización CUM a todos los medicamentos.
    Respeta el estándar seleccionado (con cero o sin cero).
    Retorna el número de cambios realizados.
    """
    usuarios = data.get("usuarios", [])
    cambios = 0
    
    for usuario in usuarios:
        medicamentos = usuario.get("servicios", {}).get("medicamentos", [])
        for med in medicamentos:
            cum_original = med.get("codTecnologiaSalud")
            if cum_original and isinstance(cum_original, str):
                # Paso 1: Limpiar (espacios, ceros en parte principal, guiones)
                cum_limpio = clean_cum_value(cum_original)
                
                # Paso 2: Aplicar estándar seleccionado
                cum_normalizado = normalize_cum_by_standard(cum_limpio, use_zero)
                
                if cum_normalizado != cum_original:
                    med["codTecnologiaSalud"] = cum_normalizado
                    cambios += 1
    
    return cambios