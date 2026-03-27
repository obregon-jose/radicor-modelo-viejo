"""Validaciones y auto-correcciones de usuarios."""
from typing import List, Dict, Any, Optional
from datetime import datetime
from core.vaccine_dict import VaccineDict, cum_canonical, cum_with_zero
from core.utils import parse_date_input, calc_age_from_ymd, safe_int
from config.constants import AUTO_CONSTANTS
from services.cum_normalizer import clean_cum_value, normalize_cum_by_standard

# Instancia global del diccionario (se setea desde main_window)
VACCINE_DICT = None


def set_vaccine_dict(vaccine_dict_instance):
    """Establece la instancia global del diccionario de vacunas."""
    global VACCINE_DICT
    VACCINE_DICT = vaccine_dict_instance


def determine_tipo_documento_by_age(age: Optional[int]) -> Optional[str]:
    """Determina tipo de documento según edad."""
    if age is None:
        return None
    if age < 8:
        return "RC"
    if 8 <= age <= 17:
        return "TI"
    return "CC"


def determine_tipo_usuario_by_age(age: Optional[int]) -> Optional[str]:
    """Determina tipo de usuario según edad."""
    if age is None:
        return None
    if age > 25:
        return "06"
    return "07"


def validate_user(user: Dict[str, Any], use_zero: bool = False) -> List[str]:
    """Valida usuario; si el diccionario está cargado valida también los CUMs."""
    errors: List[str] = []
    dob = user.get("fechaNacimiento")
    ymd = parse_date_input(dob) if dob else None
    if not ymd:
        errors.append("fechaNacimiento inválida")
    age = calc_age_from_ymd(ymd) if ymd else None
    expected_tipo = determine_tipo_usuario_by_age(age) if age is not None else None
    if expected_tipo and user.get("tipoUsuario") != expected_tipo:
        errors.append(f"tipoUsuario debe ser {expected_tipo}")
    expected_doc = determine_tipo_documento_by_age(age) if age is not None else None
    if expected_doc and user.get("tipoDocumentoIdentificacion") != expected_doc:
        errors.append(f"tipoDocumentoIdentificacion debe ser {expected_doc}")
    meds = user.get("servicios", {}).get("medicamentos", [])
    if not meds:
        errors.append("debe tener al menos 1 medicamento")
    for idx, m in enumerate(meds, start=1):
        code_raw = m.get("codTecnologiaSalud")
        if not code_raw:
            errors.append(f"med[{idx}].codTecnologiaSalud ausente")
        else:
            # Verificar que no tenga espacios
            if " " in str(code_raw):
                errors.append(f"med[{idx}].codTecnologiaSalud contiene espacios")
            
            # Verificar limpieza básica
            code_clean = clean_cum_value(str(code_raw))
            if str(code_raw) != code_clean:
                errors.append(f"med[{idx}].codTecnologiaSalud necesita limpieza")
            
            if VACCINE_DICT and VACCINE_DICT.loaded():
                # Buscar con versión limpia
                entry = VACCINE_DICT.find_by_cum(code_clean)
                if entry is None:
                    errors.append(f"med[{idx}].codTecnologiaSalud '{code_raw}' no está en el diccionario")
                else:
                    # Verificar formato según estándar
                    if use_zero:
                        expected = cum_with_zero(str(entry["cum"]))
                        current = cum_with_zero(code_clean)
                    else:
                        expected = cum_canonical(str(entry["cum"]))
                        current = cum_canonical(code_clean)
                        
                    if expected != current:
                        errors.append(
                            f"med[{idx}].codTecnologiaSalud formato incorrecto: "
                            f"'{code_raw}' debería ser '{expected}'"
                        )
    return errors


def autofix_user(user: Dict[str, Any], use_zero: bool = False):
    """Auto-corrige campos de un usuario."""
    dob = user.get("fechaNacimiento")
    ymd = parse_date_input(dob) if dob else None
    if ymd and ymd != dob:
        user["fechaNacimiento"] = ymd
    age = calc_age_from_ymd(user.get("fechaNacimiento")) if user.get("fechaNacimiento") else None
    tipo_usuario = determine_tipo_usuario_by_age(age) if age is not None else None
    tipo_doc = determine_tipo_documento_by_age(age) if age is not None else None
    if tipo_usuario:
        user["tipoUsuario"] = tipo_usuario
    if tipo_doc:
        user["tipoDocumentoIdentificacion"] = tipo_doc
    meds = user.setdefault("servicios", {}).setdefault("medicamentos", [])
    for i, m in enumerate(meds, start=1):
        m["consecutivo"] = i
        
        # NUEVO: Limpiar y normalizar CUM automáticamente
        cum_original = m.get("codTecnologiaSalud")
        if cum_original and isinstance(cum_original, str):
            # Paso 1: Limpiar
            cum_limpio = clean_cum_value(cum_original)
            # Paso 2: Aplicar estándar
            m["codTecnologiaSalud"] = normalize_cum_by_standard(cum_limpio, use_zero)
        
        for k, v in AUTO_CONSTANTS.items():
            if k in ("cantidadMedicamento", "diasTratamiento", "consecutivo_med_default"):
                continue
            med_key = k.replace("_medico", "") if k.endswith("_medico") else k
            if med_key in m and (m[med_key] is None or m[med_key] == ""):
                m[med_key] = v
            elif med_key not in m:
                m[med_key] = v


def default_med_entry() -> Dict[str, Any]:
    """Crea una entrada de medicamento por defecto."""
    return {
        "codPrestador": AUTO_CONSTANTS["codPrestador"],
        "numAutorizacion": AUTO_CONSTANTS["numAutorizacion"],
        "idMIPRES": AUTO_CONSTANTS["idMIPRES"],
        "fechaDispensAdmon": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "codDiagnosticoPrincipal": AUTO_CONSTANTS["codDiagnosticoPrincipal"],
        "codDiagnosticoRelacionado": AUTO_CONSTANTS["codDiagnosticoRelacionado"],
        "tipoMedicamento": AUTO_CONSTANTS["tipoMedicamento"],
        "codTecnologiaSalud": "",
        "nomTecnologiaSalud": AUTO_CONSTANTS["nomTecnologiaSalud"],
        "concentracionMedicamento": AUTO_CONSTANTS["concentracionMedicamento"],
        "unidadMedida": AUTO_CONSTANTS["unidadMedida"],
        "formaFarmaceutica": AUTO_CONSTANTS["formaFarmaceutica"],
        "unidadMinDispensa": AUTO_CONSTANTS["unidadMinDispensa"],
        "cantidadMedicamento": AUTO_CONSTANTS["cantidadMedicamento"],
        "diasTratamiento": AUTO_CONSTANTS["diasTratamiento"],
        "tipoDocumentoIdentificacion": AUTO_CONSTANTS["tipoDocumentoIdentificacion_medico"],
        "numDocumentoIdentificacion": AUTO_CONSTANTS["numDocumentoIdentificacion_medico"],
        "vrUnitMedicamento": 0,
        "vrServicio": 0,
        "conceptoRecaudo": AUTO_CONSTANTS["conceptoRecaudo"],
        "valorPagoModerador": AUTO_CONSTANTS["valorPagoModerador"],
        "numFEVPagoModerador": AUTO_CONSTANTS["numFEVPagoModerador"],
        "consecutivo": AUTO_CONSTANTS["consecutivo_med_default"]
    }