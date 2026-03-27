"""Modelos y funciones relacionadas con usuarios."""
from typing import Dict, Any, List


def create_user_from_form(numdoc: str, dob: str, sexo: str, consecutivo: int) -> Dict[str, Any]:
    """Crea un nuevo usuario con valores por defecto."""
    from core.validators import determine_tipo_documento_by_age, determine_tipo_usuario_by_age
    from core.utils import calc_age_from_ymd
    
    age = calc_age_from_ymd(dob) if dob else None
    tipo_doc = determine_tipo_documento_by_age(age) if age is not None else "CC"
    tipo_usu = determine_tipo_usuario_by_age(age) if age is not None else "07"
    
    from config.constants import AUTO_CONSTANTS
    from core.validators import default_med_entry
    
    return {
        "consecutivo": consecutivo,
        "tipoDocumentoIdentificacion": tipo_doc,
        "numDocumentoIdentificacion": numdoc,
        "tipoUsuario": tipo_usu,
        "fechaNacimiento": dob,
        "codSexo": sexo,
        "codPaisResidencia": AUTO_CONSTANTS["codPaisResidencia"],
        "codMunicipioResidencia": AUTO_CONSTANTS["codMunicipioResidencia"],
        "codZonaTerritorialResidencia": AUTO_CONSTANTS["codZonaTerritorialResidencia"],
        "incapacidad": AUTO_CONSTANTS["incapacidad"],
        "codPaisOrigen": AUTO_CONSTANTS["codPaisOrigen"],
        "servicios": {"medicamentos": [default_med_entry()]},
    }


def renumber_users(usuarios: List[Dict[str, Any]]):
    """Renumera consecutivos de usuarios."""
    for idx, u in enumerate(usuarios, start=1):
        u["consecutivo"] = idx