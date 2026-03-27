"""Módulo central con funcionalidad principal."""
from .vaccine_dict import VaccineDict, cum_canonical, cum_with_zero, cum_matches, normalize_cum
from .utils import parse_date_input, calc_age_from_ymd, compact_json_dump, safe_int
from .validators import (
    determine_tipo_documento_by_age, determine_tipo_usuario_by_age,
    validate_user, autofix_user, default_med_entry, set_vaccine_dict
)