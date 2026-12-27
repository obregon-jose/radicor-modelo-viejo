import json
from datetime import datetime
from collections import defaultdict

# === Tu lista original ===
lines = """
23/5/2026	CC	26328932
25/5/2026	CC	1109667627
25/5/2026	CC	1109667627
25/5/2026	RC	1109581502
25/5/2026	RC	1109582300
25/5/2026	RC	1109582300
25/5/2026	CC	11793464
25/5/2026	CC	12983301
25/5/2026	CC	59661103
25/5/2026	RC	1111575018
25/5/2026	RC	1111575018
25/5/2026	RC	1109582986
25/5/2026	RC	1109582986
25/5/2026	RC	1109582986
25/5/2026	RC	1109582986
25/5/2026	TI	1109547046
26/5/2026	CC	59677816
26/5/2026	CC	14941023
26/5/2026	RC	1111574657
26/5/2026	CC	66973719
26/5/2026	CC	1007426235
26/5/2026	RC	1241444998
26/5/2026	CC	38981581
26/5/2026	CC	29992256
26/5/2026	CC	1144110175
26/5/2026	CC	31228160
26/5/2026	CC	29654317
26/5/2026	CC	31445268
26/5/2026	RC	1078102228
26/5/2026	RC	1078102228
26/5/2026	RC	1078102228
26/5/2026	RC	1078102228
26/5/2026	RC	1078102228
26/5/2026	RC	1078102228
27/5/2026	CC	29991076
27/5/2026	CC	29769932
27/5/2026	CC	25434375
27/5/2026	CC	31386033
27/5/2026	RC	1232838812
27/5/2026	CC	31466417
27/5/2026	CC	25435578
27/5/2026	TI	1108645139
27/5/2026	TI	1108645139
27/5/2026	CC	38228691
28/5/2026	CC	67025389
28/5/2026	CC	1193471742
28/5/2026	CC	1059914077
28/5/2026	TI	1117033203
28/5/2026	CC	66858334
28/5/2026	CC	31254809
29/5/2026	CC	1144184791
29/5/2026	CC	41361970
29/5/2026	CC	21070758
29/5/2026	CC	31527478
29/5/2026	CC	36996645
29/5/2026	CC	1105928489
29/5/2026	RC	1110306025
29/5/2026	RC	1110306025
29/5/2026	RC	1110306025
29/5/2026	CC	94507271
29/5/2026	CC	6197213
29/5/2026	RC	1109582044
29/5/2026	RC	1109582044
29/5/2026	RC	1109582044
29/5/2026	CC	31490015
30/5/2026	CC	27276989
30/5/2026	RC	1109581126
30/5/2026	RC	1109581126
30/5/2026	RC	1109581126
30/5/2026	RC	1109581126
30/5/2026	RC	1109581126
""".strip().splitlines()

# === Distribución de horas para procedimientos por paciente ===
HORAS = ["08:00", "11:30", "15:00", "18:30", "20:30", "22:00"]

# === Agrupamos procedimientos por paciente ===
paciente_procs = defaultdict(list)
for l in lines:
    fecha, tipo, doc = l.strip().split()
    paciente_procs[(tipo, doc)].append(fecha)

# === Armamos objetos paciente respetando el modelo y reglas ===
consec_paciente = 129
result = []
for (tipo, doc), fechas in paciente_procs.items():
    # Si hay más de un proc, fechaNacimiento vacío, si quieres puedes poner una si es solo uno
    fecha_nacimiento = ""  # Puedes cambiar esto si lo necesitas paciente a paciente
    paciente = {
        "tipoDocumentoIdentificacion": tipo,
        "numDocumentoIdentificacion": doc,
        "tipoUsuario": "07",
        "fechaNacimiento": fecha_nacimiento if len(fechas) == 1 else "",
        "codSexo": "F",
        "codPaisResidencia": "170",
        "codMunicipioResidencia": "76001",
        "codZonaTerritorialResidencia": "01",
        "incapacidad": "NO",
        "consecutivo": consec_paciente,
        "codPaisOrigen": "170",
        "servicios": {
            "procedimientos": [],
            "medicamentos": []
        }
    }
    for proc_idx, fecha in enumerate(fechas):
        hora = HORAS[proc_idx % len(HORAS)]
        fecha_obj = datetime.strptime(fecha, "%d/%m/%Y")
        fecha_inicio = fecha_obj.strftime("%Y-%m-%d") + f" {hora}"
        procedimiento = {
            "codPrestador": "760011036801",
            "fechaInicioAtencion": fecha_inicio,
            "idMIPRES": None,
            "numAutorizacion": None,
            "codProcedimiento": "995201",
            "viaIngresoServicioSalud": "01",
            "modalidadGrupoServicioTecSal": "01",
            "grupoServicios": "01",
            "codServicio": 420,
            "finalidadTecnologiaSalud": "14",
            "tipoDocumentoIdentificacion": "CC",
            "numDocumentoIdentificacion": "1118304407",
            "codDiagnosticoPrincipal": "Z279",
            "codDiagnosticoRelacionado": "Z279",
            "codComplicacion": "Z279",
            "vrServicio": 5248,
            "conceptoRecaudo": "05",
            "valorPagoModerador": 0,
            "numFEVPagoModerador": None,
            "consecutivo": proc_idx + 1
        }
        paciente["servicios"]["procedimientos"].append(procedimiento)
    result.append(paciente)
    consec_paciente += 1

# === Genera el archivo único ===
with open("pacientes.json", "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=4)

print("Archivo pacientes.json generado correctamente siguiendo tu modelo y reglas.")