"""Constantes globales del editor."""

# Auto-constants para valores por defecto
AUTO_CONSTANTS = {
    "codPaisResidencia": "170",
    "codMunicipioResidencia": "76001",
    "codZonaTerritorialResidencia": "02",
    "incapacidad": "NO",
    "codPaisOrigen": "170",
    "codPrestador": "760011036801",
    "codDiagnosticoPrincipal": "Z279",
    "codDiagnosticoRelacionado": "Z279",
    "tipoMedicamento": "01",
    "concentracionMedicamento": 0,
    "unidadMedida": 176,
    "formaFarmaceutica": "C42914",
    "unidadMinDispensa": 65,
    "cantidadMedicamento": 1,
    "diasTratamiento": 1,
    "tipoDocumentoIdentificacion_medico": "CC",
    "numDocumentoIdentificacion_medico": "1118304407",
    "conceptoRecaudo": "05",
    "valorPagoModerador": 0,
    "numFEVPagoModerador": None,
    "numAutorizacion": None,
    "idMIPRES": None,
    "nomTecnologiaSalud": None,
    "consecutivo_med_default": 1
}

# Regex para fechas
DATE_INPUT_RE = r"^\s*(\d{1,2})[\/\-\s](\d{1,2})[\/\-\s](\d{4})\s*$"

# Configuración de historial
HISTORY_LIMIT = 100
AUTOSAVE_DELAY = 1500  # ms
FILTER_DEBOUNCE = 300  # ms