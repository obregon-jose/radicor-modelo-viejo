# ================================================================
# NORMALIZADOR DE REGISTRO DIARIO PAI
# ================================================================
#
# Requisitos:
#   pip install openpyxl pandas
#
# Características:
#   - Hoja: "Registro Diario"
#   - Fila 1: encabezados de grupo
#   - Fila 2: encabezados de campos
#   - Datos desde fila 3
#   - A y B ignoradas
#   - C = Fecha de atención
#   - Una fila por vacuna aplicada
#   - Tabla PERSONAS
#   - Tabla VACUNAS
#   - Filtro por fecha
#   - Filtro por rango de fechas
#   - Procesamiento en memoria
#   - Interfaz Tkinter
#
# ================================================================

import os
import re
import threading
import traceback
from datetime import datetime, date
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import pandas as pd
from openpyxl import load_workbook
from openpyxl.utils import column_index_from_string


# ================================================================
# CONFIGURACIÓN GENERAL
# ================================================================

NOMBRE_HOJA = "Registro Diario"

FILA_GRUPO = 1
FILA_ENCABEZADO = 2
FILA_DATOS = 3

# A y B se ignoran
COLUMNA_FECHA = "C"

# Última columna conocida del archivo
ULTIMA_COLUMNA = "LA"


# ================================================================
# CAMPOS FIJOS
# ================================================================

# C en adelante.
#
# PERSONAS contiene los datos principales de identificación y
# caracterización.
#
# Se mantienen las letras originales del Excel.
# ================================================================

COLUMNAS_PERSONA = {
    "fecha_atencion": "C",
    "tipo_identificacion": "D",
    "numero_identificacion": "E",
    "primer_nombre": "F",
    "segundo_nombre": "G",
    "primer_apellido": "H",
    "segundo_apellido": "I",
    "fecha_nacimiento": "J",
    "anos": "K",
    "meses": "L",
    "dias": "M",
    "total_meses": "N",
    "esquema_completo": "O",
    "sexo": "P",
    "genero": "Q",
    "orientacion_sexual": "R",
    "poblacion_clave": "S",
    "consumidor_droga": "T",
    "edad_gestacional": "U",
    "pais_nacimiento": "V",
    "estatus_migratorio": "W",
    "lugar_parto": "X",
    "regimen_afiliacion": "Y",
    "aseguradora": "Z",
    "pertenencia_etnica": "AA",
    "desplazado": "AB",
    "discapacitado": "AC",
    "victima_conflicto": "AD",
    "estudia_actualmente": "AE",
    "pais_residencia": "AF",
    "departamento_residencia": "AG",
    "municipio_residencia": "AH",
    "barrio_corregimiento": "AI",
    "comuna_localidad": "AJ",
    "area": "AK",
    "tipo_via": "AL",
    "numero_letra_via": "AM",
    "numero": "AN",
    "numero_letra": "AO",
    "direccion": "AP",
    "celular": "AQ",
    "email": "AR",
    "autoriza_llamadas": "AS",
    "autoriza_correo": "AT",
    "contraindicacion": "AU",
    "contraindicacion_cual": "AV",
    "reaccion_biologico": "AW",
    "reaccion_biologico_cual": "AX",
    "condicion_usuaria": "AY",
    "fum": "AZ",
    "semanas_gestacion": "BA",
    "fecha_probable_parto": "BB",
    "embarazos_previos": "BC",
    "fecha_registro_antecedente": "BD",
    "antecedente_tipo": "BE",
    "antecedente_descripcion": "BF",
    "observaciones_especiales": "BG",
}


# ================================================================
# DATOS DE MADRE
# ================================================================

COLUMNAS_MADRE = {
    "madre_tipo_identificacion": "BH",
    "madre_numero_identificacion": "BI",
    "madre_primer_nombre": "BJ",
    "madre_segundo_nombre": "BK",
    "madre_primer_apellido": "BL",
    "madre_segundo_apellido": "BM",
    "madre_correo": "BN",
    "madre_celular": "BO",
    "madre_regimen": "BP",
    "madre_etnia": "BQ",
    "madre_desplazado": "BR",
}


# ================================================================
# DATOS DEL CUIDADOR
# ================================================================

COLUMNAS_CUIDADOR = {
    "cuidador_tipo_identificacion": "BS",
    "cuidador_numero_identificacion": "BT",
    "cuidador_primer_nombre": "BU",
    "cuidador_segundo_nombre": "BV",
    "cuidador_primer_apellido": "BW",
    "cuidador_segundo_apellido": "BX",
    "cuidador_parentesco": "BY",
    "cuidador_correo": "BZ",
    "cuidador_celular": "CA",
}


# ================================================================
# CAMPOS ADMINISTRATIVOS
# ================================================================
#
# IMPORTANTE:
#
# KX, KY, KZ y LA NO SON VACUNAS.
#
# KX = Responsable / vacunador
# KY = Registro ingresado al PAI
# KZ = Motivo de no ingreso
# LA = Observaciones
#
# ================================================================

COLUMNAS_ADMINISTRATIVAS = {
    "vacunador": "KX",
    "convenio": "KY",
    "up_paiweb": "KZ",
    "up_cv": "LA",
}


# ================================================================
# IDENTIFICADOR DE PACIENTE
# ================================================================

def construir_id_paciente(fila):
    """
    Construye un identificador estable para el paciente.

    Preferencia:
        Tipo ID + Número ID

    Si no existen:
        nombre + apellido + fecha nacimiento
    """

    tipo_id = limpiar(fila.get("tipo_identificacion"))
    numero_id = limpiar(fila.get("numero_identificacion"))

    if tipo_id or numero_id:
        return f"{tipo_id}_{numero_id}".strip("_")

    nombre = " ".join(
        [
            limpiar(fila.get("primer_nombre")),
            limpiar(fila.get("segundo_nombre")),
            limpiar(fila.get("primer_apellido")),
            limpiar(fila.get("segundo_apellido")),
        ]
    ).strip()

    fecha = fila.get("fecha_nacimiento")

    if isinstance(fecha, datetime):
        fecha = fecha.strftime("%Y-%m-%d")
    elif isinstance(fecha, date):
        fecha = fecha.strftime("%Y-%m-%d")
    else:
        fecha = limpiar(fecha)

    return f"{nombre}_{fecha}".strip("_")


# ================================================================
# IDENTIFICADOR FAMILIAR
# ================================================================

def construir_id_familiar(fila):
    """
    Construye ID del familiar/cuidador.

    Si existe identificación del cuidador:
        CU_<tipo>_<numero>

    Si no:
        vacío
    """

    tipo_id = limpiar(fila.get("cuidador_tipo_identificacion"))
    numero_id = limpiar(fila.get("cuidador_numero_identificacion"))

    if tipo_id or numero_id:
        return f"CU_{tipo_id}_{numero_id}".strip("_")

    return ""


# ================================================================
# LIMPIEZA
# ================================================================

def limpiar(valor):
    """
    Convierte valores de Excel a texto limpio.
    """

    if valor is None:
        return ""

    if isinstance(valor, float):
        if pd.isna(valor):
            return ""

        if valor.is_integer():
            return str(int(valor))

    if isinstance(valor, datetime):
        return valor.strftime("%Y-%m-%d")

    if isinstance(valor, date):
        return valor.strftime("%Y-%m-%d")

    texto = str(valor).strip()

    if texto.lower() in {
        "nan",
        "none",
        "nat",
        "null",
    }:
        return ""

    return texto


# ================================================================
# CONVERSIÓN DE LETRA DE EXCEL A NÚMERO
# ================================================================

def columna_numero(letra):
    return column_index_from_string(letra)


# ================================================================
# LECTURA DE CELDA
# ================================================================

def obtener_celda(ws, fila, columna):
    """
    Obtiene directamente una celda mediante letra Excel.

    Esto evita por completo el problema de:
        IndexError: index XX is out of bounds
    """

    return ws[f"{columna}{fila}"].value


# ================================================================
# NORMALIZAR FECHA
# ================================================================

def convertir_fecha(valor):
    """
    Convierte valores Excel a date.
    """

    if valor is None or valor == "":
        return None

    if isinstance(valor, datetime):
        return valor.date()

    if isinstance(valor, date):
        return valor

    try:
        fecha = pd.to_datetime(
            valor,
            dayfirst=True,
            errors="coerce"
        )

        if pd.isna(fecha):
            return None

        return fecha.date()

    except Exception:
        return None


# ================================================================
# DEFINICIÓN DE VACUNAS
# ================================================================
#
# Cada vacuna tiene:
#
#   nombre
#   columnas
#   estructura
#
# Las columnas son SIEMPRE las columnas reales del Excel.
#
# ================================================================

VACUNAS = []


def agregar_vacuna(numero, nombre, columnas, campos):
    VACUNAS.append(
        {
            "numero": numero,
            "nombre": nombre,
            "columnas": columnas,
            "campos": campos,
        }
    )


# ------------------------------------------------
# VACUNA 1
# ------------------------------------------------

agregar_vacuna(
    1,
    "BCG",
    ["CC", "CD", "CE", "CF", "CG", "CH"],
    [
        "dosis",
        "lote",
        "jeringa",
        "lote_jeringa",
        "lote_diluyente",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 2
# ------------------------------------------------

agregar_vacuna(
    2,
    "HEPATITIS B",
    ["CI", "CJ", "CK", "CL", "CM"],
    [
        "dosis",
        "lote",
        "jeringa",
        "lote_jeringa",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 3
# ------------------------------------------------

agregar_vacuna(
    3,
    "HEPATITIS B RESOLUCION 0459/2012",
    ["CN", "CO", "CP", "CQ", "CR"],
    [
        "dosis",
        "lote",
        "jeringa",
        "lote_jeringa",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 4
# ------------------------------------------------

agregar_vacuna(
    4,
    "POBLACION PRIORIZADA HEPATITIS B",
    ["CS", "CT", "CU", "CV", "CW"],
    [
        "dosis",
        "lote",
        "jeringa",
        "lote_jeringa",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 5
# ------------------------------------------------

agregar_vacuna(
    5,
    "ANTIPOLIO INACTIVADA VIP",
    ["CX", "CY", "CZ", "DA", "DB"],
    [
        "dosis",
        "lote",
        "jeringa",
        "lote_jeringa",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 6
# ------------------------------------------------

agregar_vacuna(
    6,
    "HEXAVALENTE DPTa-HB-Hib-VIP",
    ["DC", "DD", "DE", "DF", "DG"],
    [
        "dosis",
        "lote",
        "jeringa",
        "lote_diluyente",
        "lote_jeringa",
    ],
)


# ------------------------------------------------
# VACUNA 7
# ------------------------------------------------

agregar_vacuna(
    7,
    "PENTAVALENTE DPT-HB-Hib",
    ["DH", "DI", "DJ", "DK", "DL"],
    [
        "dosis",
        "lote",
        "jeringa",
        "lote_jeringa",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 8
# ------------------------------------------------

agregar_vacuna(
    8,
    "DPT",
    ["DM", "DN", "DO", "DP", "DQ"],
    [
        "dosis",
        "lote",
        "jeringa",
        "lote_jeringa",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 9
# ------------------------------------------------

agregar_vacuna(
    9,
    "TdAP ACELULAR PEDIATRICA",
    ["DR", "DS", "DT", "DU", "DV"],
    [
        "dosis",
        "lote",
        "jeringa",
        "lote_jeringa",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 10
# ------------------------------------------------

agregar_vacuna(
    10,
    "ROTAVIRUS",
    ["DW", "DX", "DY"],
    [
        "dosis",
        "lote",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 11
# ------------------------------------------------

agregar_vacuna(
    11,
    "NEUMOCOCO CONJUGADA TRECEVALENTE",
    ["DZ", "EA", "EB", "EC", "ED", "EE"],
    [
        "tipo_neumococo",
        "dosis",
        "lote",
        "jeringa",
        "lote_jeringa",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 12
# ------------------------------------------------

agregar_vacuna(
    12,
    "SRP TRIPLE VIRAL",
    ["EF", "EG", "EH", "EI", "EJ", "EK"],
    [
        "dosis",
        "lote",
        "jeringa",
        "lote_jeringa",
        "lote_diluyente",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 13
# ------------------------------------------------

agregar_vacuna(
    13,
    "SR DOBLE VIRAL",
    ["EL", "EM", "EN", "EO", "EP", "EQ"],
    [
        "dosis",
        "lote",
        "jeringa",
        "lote_jeringa",
        "lote_diluyente",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 14
# ------------------------------------------------

agregar_vacuna(
    14,
    "FIEBRE AMARILLA",
    ["ER", "ES", "ET", "EU", "EV", "EW"],
    [
        "dosis",
        "lote",
        "jeringa",
        "lote_jeringa",
        "lote_diluyente",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 15
# ------------------------------------------------

agregar_vacuna(
    15,
    "HEPATITIS A",
    ["EX", "EY", "EZ", "FA", "FB"],
    [
        "dosis",
        "lote",
        "jeringa",
        "lote_jeringa",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 16
# ------------------------------------------------

agregar_vacuna(
    16,
    "VARICELA",
    ["FC", "FD", "FE", "FF", "FG", "FH"],
    [
        "dosis",
        "lote",
        "jeringa",
        "lote_jeringa",
        "lote_diluyente",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 17
# ------------------------------------------------

agregar_vacuna(
    17,
    "TOXOIDE TETANICO DIFTERICO ADULTOS Td",
    ["FI", "FJ", "FK", "FL", "FM"],
    [
        "dosis",
        "lote",
        "jeringa",
        "lote_jeringa",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 18
# ------------------------------------------------

agregar_vacuna(
    18,
    "Tdap ACELULAR",
    ["FN", "FO", "FP", "FQ", "FR"],
    [
        "dosis",
        "lote",
        "jeringa",
        "lote_jeringa",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 19
# ------------------------------------------------

agregar_vacuna(
    19,
    "VIRUS SINCITIAL RESPIRATORIO VSR",
    ["FS", "FT", "FU", "FV", "FW", "FX"],
    [
        "dosis",
        "lote",
        "jeringa",
        "lote_jeringa",
        "lote_diluyente",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 20
# ------------------------------------------------

agregar_vacuna(
    20,
    "INFLUENZA",
    ["FY", "FZ", "GA", "GB", "GC"],
    [
        "dosis",
        "lote",
        "jeringa",
        "lote_jeringa",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 21
# ------------------------------------------------

agregar_vacuna(
    21,
    "MENINGOCOCO",
    ["GD", "GE", "GF", "GG", "GH", "GI"],
    [
        "dosis",
        "lote",
        "jeringa",
        "lote_jeringa",
        "lote_diluyente",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 22
# ------------------------------------------------

agregar_vacuna(
    22,
    "DENGUE",
    ["GJ", "GK", "GL", "GM", "GN"],
    [
        "dosis",
        "lote",
        "jeringa",
        "lote_jeringa",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 23
# ------------------------------------------------

agregar_vacuna(
    23,
    "VPH",
    ["GO", "GP", "GQ", "GR", "GS"],
    [
        "dosis",
        "lote",
        "jeringa",
        "lote_jeringa",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 24
# ------------------------------------------------

agregar_vacuna(
    24,
    "MONKEYPOX",
    ["GT", "GU", "GV", "GW", "GX"],
    [
        "dosis",
        "lote",
        "jeringa",
        "lote_jeringa",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 25
# ------------------------------------------------

agregar_vacuna(
    25,
    "ANTIRRABICA HUMANA PRE/POST EXPOSICION",
    ["GY", "GZ", "HA", "HB", "HC", "HD"],
    [
        "dosis",
        "lote",
        "jeringa",
        "lote_jeringa",
        "lote_diluyente",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 26
# ------------------------------------------------

agregar_vacuna(
    26,
    "INMUNOGLOBULINA ANTIRRABICA HETEROLOGA",
    ["HE", "HF", "HG", "HH"],
    [
        "numero_frascos_utilizados",
        "lote",
        "jeringa",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 27
# ------------------------------------------------

agregar_vacuna(
    27,
    "INMUNOGLOBULINA ANTIRRABICA HOMOLOGA",
    ["HI", "HJ", "HK", "HL"],
    [
        "numero_frascos_utilizados",
        "lote",
        "jeringa",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 28
# ------------------------------------------------

agregar_vacuna(
    28,
    "INMUNOGLOBULINA ANTI HEPATITIS B",
    ["HM", "HN", "HO", "HP"],
    [
        "numero_frascos_utilizados",
        "lote",
        "jeringa",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 29
# ------------------------------------------------

agregar_vacuna(
    29,
    "INMUNOGLOBULINA ANTI TETANICA",
    ["HQ", "HR", "HS", "HT"],
    [
        "numero_frascos_utilizados",
        "lote",
        "jeringa",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 30
# ------------------------------------------------

agregar_vacuna(
    30,
    "ANTI TOXINA DIFTERICA",
    ["HU", "HV", "HW", "HX"],
    [
        "numero_frascos_utilizados",
        "lote",
        "jeringa",
        "observacion",
    ],
)


# ------------------------------------------------
# VACUNA 31
# ------------------------------------------------

agregar_vacuna(
    31,
    "COVID-19",
    ["HY", "HZ", "IA", "IB", "IC", "ID"],
    [
        "dosis",
        "laboratorio",
        "lote",
        "jeringa",
        "lote_jeringa",
        "lote_diluyente",
    ],
)


# ================================================================
# VACUNAS 32 A 50
# ================================================================
#
# Desde IE hasta JP:
#
# Cada vacuna usa DOS columnas:
#   Dosis
#   Lote
#
# Las columnas se toman consecutivamente.
#
# ================================================================

def generar_vacunas_dos_campos(
    numero_inicio,
    numero_fin,
    columna_inicio,
    nombres=None
):
    """
    Genera vacunas de estructura:

        Dosis | Lote

    consecutivamente.
    """

    inicio = columna_numero(columna_inicio)

    numero = numero_inicio

    for idx in range(inicio, inicio + ((numero_fin - numero_inicio + 1) * 2), 2):

        from openpyxl.utils import get_column_letter

        col_dosis = get_column_letter(idx)
        col_lote = get_column_letter(idx + 1)

        nombre = (
            nombres.get(numero, f"VACUNA {numero}")
            if nombres
            else f"VACUNA {numero}"
        )

        agregar_vacuna(
            numero,
            nombre,
            [col_dosis, col_lote],
            [
                "dosis",
                "lote",
            ],
        )

        numero += 1


NOMBRES_32_50 = {
    32: "HEPATITIS B",
    33: "PENTAVALENTE",
    34: "HEXAVALENTE",
    35: "TETRAVALENTE",
    36: "TdAP ACELULAR PEDIATRICA",
    37: "TOXOIDE TETANICO DIFTERICO PEDIATRICO",
    38: "ROTAVIRUS",
    39: "NEUMOCOCO CONJUGADA TRECEVALENTE",
    40: "NEUMOCOCO CONJUGADA QUINCEVALENTE",
    41: "NEUMOCOCO POLISACARIDO",
    42: "SRP TRIPLE VIRAL",
    43: "TRIPLE VIRAL + VARICELA",
    44: "FIEBRE AMARILLA",
    45: "HEPATITIS A",
    46: "HEPATITIS A + B",
    47: "VARICELA",
    48: "TOXOIDE TETANICO DIFTERICO ADULTOS Td",
    49: "Tdap ACELULAR",
    50: "Tdap ACELULAR OTROS",
}


generar_vacunas_dos_campos(
    32,
    50,
    "IE",
    NOMBRES_32_50
)


# ================================================================
# VACUNA 51
# ================================================================

agregar_vacuna(
    51,
    "INFLUENZA",
    ["JQ", "JR", "JS"],
    [
        "dosis",
        "lote",
        "observacion",
    ],
)


# ================================================================
# VACUNAS 52 EN ADELANTE
# ================================================================
#
# Desde JT hasta LA.
#
# Estructura:
#
#   Dosis
#   Lote
#   Observación
#
# ================================================================

def generar_vacunas_tres_campos(
    numero_inicio,
    columna_inicio,
    columna_fin
):
    from openpyxl.utils import get_column_letter

    inicio = columna_numero(columna_inicio)
    fin = columna_numero(columna_fin)

    numero = numero_inicio

    for idx in range(inicio, fin + 1, 3):

        if idx + 2 > fin:
            break

        col1 = get_column_letter(idx)
        col2 = get_column_letter(idx + 1)
        col3 = get_column_letter(idx + 2)

        agregar_vacuna(
            numero,
            f"VACUNA {numero}",
            [col1, col2, col3],
            [
                "dosis",
                "lote",
                "observacion",
            ],
        )

        numero += 1


generar_vacunas_tres_campos(
    52,
    "JT",
    "LA"
)


# ================================================================
# CORRECCIÓN IMPORTANTE
# ================================================================
#
# KX, KY, KZ y LA son administrativos.
#
# Por lo tanto, aunque LA aparezca dentro del rango final, NO
# debe procesarse como vacuna.
#
# Eliminamos cualquier vacuna que contenga columnas administrativas.
# ================================================================

COLUMNAS_ADMIN = set(
    COLUMNAS_ADMINISTRATIVAS.values()
)


VACUNAS = [
    vacuna
    for vacuna in VACUNAS
    if not any(
        col in COLUMNAS_ADMIN
        for col in vacuna["columnas"]
    )
]


# ================================================================
# DICCIONARIO DE ENCABEZADOS
# ================================================================

def leer_encabezados(ws):
    """
    Lee los encabezados de fila 1 y fila 2.
    """

    encabezados = {}

    max_col = columna_numero(ULTIMA_COLUMNA)

    for col_num in range(1, max_col + 1):

        from openpyxl.utils import get_column_letter

        letra = get_column_letter(col_num)

        grupo = limpiar(
            ws.cell(FILA_GRUPO, col_num).value
        )

        campo = limpiar(
            ws.cell(FILA_ENCABEZADO, col_num).value
        )

        encabezados[letra] = {
            "grupo": grupo,
            "campo": campo,
        }

    return encabezados


# ================================================================
# ANALISIS DE ARCHIVO
# ================================================================

def analizar_archivo(ruta, progreso=None):
    """
    Carga el archivo una sola vez en memoria.

    Devuelve:

        {
            "filas": [...],
            "fechas": [...],
            "min_fecha": ...,
            "max_fecha": ...,
            "total_filas": ...
        }
    """

    if progreso:
        progreso("Abriendo archivo...")

    wb = load_workbook(
        ruta,
        read_only=True,
        data_only=True
    )

    if NOMBRE_HOJA not in wb.sheetnames:
        wb.close()

        raise Exception(
            f'No se encontró la hoja "{NOMBRE_HOJA}".\n\n'
            f"Hojas disponibles:\n"
            + "\n".join(wb.sheetnames)
        )

    ws = wb[NOMBRE_HOJA]

    if ws.max_row < FILA_DATOS:
        wb.close()

        raise Exception(
            f'La hoja "{NOMBRE_HOJA}" no contiene datos '
            f"desde la fila {FILA_DATOS}."
        )

    if progreso:
        progreso(
            f"Analizando {ws.max_row - 2:,} registros..."
        )

    datos = []

    total = ws.max_row - FILA_DATOS + 1

    for contador, fila in enumerate(
        ws.iter_rows(
            min_row=FILA_DATOS,
            max_row=ws.max_row,
            min_col=3,
            max_col=column_index_from_string(ULTIMA_COLUMNA),
            values_only=False
        ),
        start=1
    ):

        registro = {}

        for celda in fila:
            registro[
                celda.column_letter
            ] = celda.value

        # --------------------------------------------
        # Fecha
        # --------------------------------------------

        fecha = convertir_fecha(
            registro.get(COLUMNA_FECHA)
        )

        registro["_fecha"] = fecha

        # --------------------------------------------
        # ID paciente
        # --------------------------------------------

        registro_temp = {}

        for campo, columna in COLUMNAS_PERSONA.items():
            registro_temp[campo] = registro.get(
                columna
            )

        for campo, columna in COLUMNAS_MADRE.items():
            registro_temp[campo] = registro.get(
                columna
            )

        for campo, columna in COLUMNAS_CUIDADOR.items():
            registro_temp[campo] = registro.get(
                columna
            )

        registro_temp["fecha_atencion"] = fecha

        registro["ID_PACIENTE"] = construir_id_paciente(
            registro_temp
        )

        registro["ID_FAMILIAR"] = construir_id_familiar(
            registro_temp
        )

        datos.append(registro)

        if progreso and (
            contador % 500 == 0
            or contador == total
        ):
            porcentaje = int(
                contador / total * 100
            )

            progreso(
                f"Analizando archivo... "
                f"{contador:,}/{total:,} "
                f"({porcentaje}%)"
            )

    wb.close()

    fechas = [
        registro["_fecha"]
        for registro in datos
        if registro["_fecha"] is not None
    ]

    min_fecha = min(fechas) if fechas else None
    max_fecha = max(fechas) if fechas else None

    return {
        "filas": datos,
        "fechas": sorted(set(fechas)),
        "min_fecha": min_fecha,
        "max_fecha": max_fecha,
        "total_filas": len(datos),
    }


# ================================================================
# DETERMINAR SI VACUNA TIENE INFORMACIÓN
# ================================================================

def vacuna_tiene_datos(registro, vacuna):
    """
    Una vacuna se considera registrada si por lo menos una de
    sus columnas tiene información.
    """

    for columna in vacuna["columnas"]:

        valor = registro.get(columna)

        if valor is None:
            continue

        if isinstance(valor, str):
            if valor.strip() == "":
                continue

        if pd.isna(valor) if isinstance(valor, float) else False:
            continue

        return True

    return False


# ================================================================
# EXTRAER INFORMACIÓN DE VACUNA
# ================================================================

def extraer_vacuna(registro, vacuna):

    resultado = {}

    for campo, columna in zip(
        vacuna["campos"],
        vacuna["columnas"]
    ):
        resultado[campo] = limpiar(
            registro.get(columna)
        )

    return resultado


# ================================================================
# FILTRAR REGISTROS POR FECHA
# ================================================================

def filtrar_fechas(
    filas,
    modo,
    fecha_inicio=None,
    fecha_fin=None
):
    """
    modo:

        "TODAS"
        "FECHA"
        "RANGO"
    """

    if modo == "TODAS":
        return filas

    if modo == "FECHA":

        if fecha_inicio is None:
            return []

        return [
            fila
            for fila in filas
            if fila["_fecha"] == fecha_inicio
        ]

    if modo == "RANGO":

        if fecha_inicio is None or fecha_fin is None:
            return []

        return [
            fila
            for fila in filas
            if fila["_fecha"] is not None
            and fecha_inicio <= fila["_fecha"] <= fecha_fin
        ]

    return filas


# ================================================================
# CREAR TABLA PERSONAS
# ================================================================

def crear_personas(filas):

    registros = {}

    for fila in filas:

        persona = {}

        # --------------------------------------------
        # Datos principales
        # --------------------------------------------

        for campo, columna in COLUMNAS_PERSONA.items():
            persona[campo] = fila.get(columna)

        # --------------------------------------------
        # Madre
        # --------------------------------------------

        for campo, columna in COLUMNAS_MADRE.items():
            persona[campo] = fila.get(columna)

        # --------------------------------------------
        # Cuidador
        # --------------------------------------------

        for campo, columna in COLUMNAS_CUIDADOR.items():
            persona[campo] = fila.get(columna)

        # --------------------------------------------
        # IDs
        # --------------------------------------------

        persona["ID_PACIENTE"] = fila.get(
            "ID_PACIENTE",
            ""
        )

        persona["ID_FAMILIAR"] = fila.get(
            "ID_FAMILIAR",
            ""
        )

        # --------------------------------------------
        # Administrativo
        # --------------------------------------------

        for campo, columna in COLUMNAS_ADMINISTRATIVAS.items():
            persona[campo] = fila.get(columna)

        # --------------------------------------------
        # Un registro por paciente
        # --------------------------------------------

        clave = persona["ID_PACIENTE"]

        if not clave:
            clave = (
                str(len(registros))
            )

        registros[clave] = persona

    return pd.DataFrame(
        list(registros.values())
    )


# ================================================================
# CREAR TABLA VACUNAS
# ================================================================

def crear_vacunas(filas, progreso=None):

    resultados = []

    total = len(filas)

    contador = 0

    for fila in filas:

        contador += 1

        # --------------------------------------------
        # Datos comunes
        # --------------------------------------------

        fecha = fila.get("_fecha")

        fecha_texto = (
            fecha.strftime("%Y-%m-%d")
            if fecha
            else ""
        )

        id_paciente = fila.get(
            "ID_PACIENTE",
            ""
        )

        id_familiar = fila.get(
            "ID_FAMILIAR",
            ""
        )

        vacunador = limpiar(
            fila.get(
                COLUMNAS_ADMINISTRATIVAS["vacunador"]
            )
        )

        convenio = limpiar(
            fila.get(
                COLUMNAS_ADMINISTRATIVAS["convenio"]
            )
        )

        up_paiweb = limpiar(
            fila.get(
                COLUMNAS_ADMINISTRATIVAS["up_paiweb"]
            )
        )

        up_cv = limpiar(
            fila.get(
                COLUMNAS_ADMINISTRATIVAS["up_cv"]
            )
        )

        # --------------------------------------------
        # Recorrer vacunas
        # --------------------------------------------

        for vacuna in VACUNAS:

            if not vacuna_tiene_datos(
                fila,
                vacuna
            ):
                continue

            datos = extraer_vacuna(
                fila,
                vacuna
            )

            registro = {
                "id": len(resultados) + 1,
                "fecha_atencion": fecha_texto,
                "ID_PACIENTE": id_paciente,
                "ID_FAMILIAR": id_familiar,
                "vacuna": vacuna["nombre"],
                "vacuna_numero": vacuna["numero"],
                "vacunador": vacunador,
                "convenio": convenio,
                "up_paiweb": up_paiweb,
                "up_cv": up_cv,
            }

            # ----------------------------------------
            # Agregar campos de vacuna
            # ----------------------------------------

            for campo in [
                "dosis",
                "lote",
                "jeringa",
                "lote_jeringa",
                "lote_diluyente",
                "observacion",
                "tipo_neumococo",
                "numero_frascos_utilizados",
                "laboratorio",
            ]:
                registro[campo] = datos.get(
                    campo,
                    ""
                )

            resultados.append(
                registro
            )

        if progreso and (
            contador % 100 == 0
            or contador == total
        ):
            porcentaje = int(
                contador / max(total, 1) * 100
            )

            progreso(
                f"Normalizando vacunas... "
                f"{contador:,}/{total:,} "
                f"({porcentaje}%)"
            )

    return pd.DataFrame(resultados)


# ================================================================
# ORDENAR COLUMNAS VACUNAS
# ================================================================

def ordenar_vacunas(df):

    columnas = [
        "id",
        "fecha_atencion",
        "ID_PACIENTE",
        "ID_FAMILIAR",
        "vacuna",
        "vacuna_numero",
        "dosis",
        "lote",
        "jeringa",
        "lote_jeringa",
        "lote_diluyente",
        "observacion",
        "tipo_neumococo",
        "numero_frascos_utilizados",
        "laboratorio",
        "vacunador",
        "convenio",
        "up_paiweb",
        "up_cv",
    ]

    existentes = [
        columna
        for columna in columnas
        if columna in df.columns
    ]

    return df[existentes]


# ================================================================
# EXPORTAR EXCEL
# ================================================================

def exportar_excel(
    personas,
    vacunas,
    ruta_salida,
    progreso=None
):

    if progreso:
        progreso("Generando archivo Excel...")

    with pd.ExcelWriter(
        ruta_salida,
        engine="openpyxl"
    ) as writer:

        personas.to_excel(
            writer,
            sheet_name="PERSONAS",
            index=False
        )

        vacunas.to_excel(
            writer,
            sheet_name="VACUNAS",
            index=False
        )

    # --------------------------------------------
    # Ajustar ancho de columnas
    # --------------------------------------------

    wb = load_workbook(
        ruta_salida
    )

    for ws in wb.worksheets:

        for columna in ws.columns:

            max_length = 0

            letra = columna[0].column_letter

            for celda in columna:

                try:
                    longitud = len(
                        str(celda.value)
                    )

                    if longitud > max_length:
                        max_length = longitud

                except Exception:
                    pass

            ws.column_dimensions[
                letra
            ].width = min(
                max(max_length + 2, 10),
                45
            )

        # Congelar encabezado
        ws.freeze_panes = "A2"

        # Autofiltro
        if ws.max_row > 1:
            ws.auto_filter.ref = ws.dimensions

    wb.save(ruta_salida)

    if progreso:
        progreso(
            f"Archivo guardado:\n{ruta_salida}"
        )


# ================================================================
# PROCESAMIENTO FINAL
# ================================================================

def normalizar_datos(
    datos_memoria,
    modo,
    fecha_inicio=None,
    fecha_fin=None,
    ruta_salida=None,
    progreso=None
):

    filas = datos_memoria["filas"]

    if progreso:
        progreso("Aplicando filtro de fechas...")

    filas_filtradas = filtrar_fechas(
        filas,
        modo,
        fecha_inicio,
        fecha_fin
    )

    if not filas_filtradas:
        raise Exception(
            "No existen registros para el criterio de "
            "fecha seleccionado."
        )

    if progreso:
        progreso(
            f"Registros seleccionados: "
            f"{len(filas_filtradas):,}"
        )

    # --------------------------------------------
    # Personas
    # --------------------------------------------

    if progreso:
        progreso("Construyendo tabla PERSONAS...")

    personas = crear_personas(
        filas_filtradas
    )

    # --------------------------------------------
    # Vacunas
    # --------------------------------------------

    vacunas = crear_vacunas(
        filas_filtradas,
        progreso
    )

    vacunas = ordenar_vacunas(
        vacunas
    )

    # --------------------------------------------
    # Exportar
    # --------------------------------------------

    exportar_excel(
        personas,
        vacunas,
        ruta_salida,
        progreso
    )

    return {
        "personas": personas,
        "vacunas": vacunas,
        "registros": len(filas_filtradas),
    }


# ================================================================
# INTERFAZ TKINTER
# ================================================================

class Aplicacion:

    def __init__(self, root):

        self.root = root

        self.root.title(
            "Normalizador PAI - Registro Diario"
        )

        self.root.geometry(
            "900x650"
        )

        self.root.minsize(
            800,
            550
        )

        # --------------------------------------------
        # Variables
        # --------------------------------------------

        self.archivo = None
        self.datos_memoria = None

        self.modo_fecha = tk.StringVar(
            value="TODAS"
        )

        self.fecha_inicio = tk.StringVar()
        self.fecha_fin = tk.StringVar()

        self.estado = tk.StringVar(
            value="Seleccione un archivo Excel."
        )

        self.progreso = tk.DoubleVar(
            value=0
        )

        self.crear_interfaz()

    # ============================================================
    # INTERFAZ
    # ============================================================

    def crear_interfaz(self):

        contenedor = ttk.Frame(
            self.root,
            padding=20
        )

        contenedor.pack(
            fill="both",
            expand=True
        )

        # --------------------------------------------
        # Título
        # --------------------------------------------

        titulo = ttk.Label(
            contenedor,
            text="NORMALIZADOR DE REGISTRO DIARIO PAI",
            font=("Segoe UI", 18, "bold")
        )

        titulo.pack(
            pady=(0, 5)
        )

        subtitulo = ttk.Label(
            contenedor,
            text=(
                "Convierte el formato horizontal de vacunas "
                "a una vacuna por fila"
            ),
            font=("Segoe UI", 10)
        )

        subtitulo.pack(
            pady=(0, 20)
        )

        # --------------------------------------------
        # Archivo
        # --------------------------------------------

        frame_archivo = ttk.LabelFrame(
            contenedor,
            text="Archivo de entrada",
            padding=15
        )

        frame_archivo.pack(
            fill="x",
            pady=5
        )

        self.label_archivo = ttk.Label(
            frame_archivo,
            text="No se ha seleccionado archivo."
        )

        self.label_archivo.pack(
            side="left",
            fill="x",
            expand=True
        )

        boton_archivo = ttk.Button(
            frame_archivo,
            text="Seleccionar Excel",
            command=self.seleccionar_archivo
        )

        boton_archivo.pack(
            side="right"
        )

        # --------------------------------------------
        # Información
        # --------------------------------------------

        self.info = ttk.Label(
            contenedor,
            text="",
            foreground="#145DA0",
            font=("Segoe UI", 10)
        )

        self.info.pack(
            pady=10
        )

        # --------------------------------------------
        # Fechas
        # --------------------------------------------

        frame_fechas = ttk.LabelFrame(
            contenedor,
            text="Criterio de procesamiento",
            padding=15
        )

        frame_fechas.pack(
            fill="x",
            pady=5
        )

        ttk.Radiobutton(
            frame_fechas,
            text="Todas las fechas",
            variable=self.modo_fecha,
            value="TODAS",
            command=self.actualizar_controles_fecha
        ).grid(
            row=0,
            column=0,
            sticky="w",
            padx=5,
            pady=5
        )

        ttk.Radiobutton(
            frame_fechas,
            text="Fecha específica",
            variable=self.modo_fecha,
            value="FECHA",
            command=self.actualizar_controles_fecha
        ).grid(
            row=1,
            column=0,
            sticky="w",
            padx=5,
            pady=5
        )

        ttk.Radiobutton(
            frame_fechas,
            text="Rango de fechas",
            variable=self.modo_fecha,
            value="RANGO",
            command=self.actualizar_controles_fecha
        ).grid(
            row=2,
            column=0,
            sticky="w",
            padx=5,
            pady=5
        )

        ttk.Label(
            frame_fechas,
            text="Desde:"
        ).grid(
            row=1,
            column=1,
            padx=5
        )

        self.entry_inicio = ttk.Entry(
            frame_fechas,
            textvariable=self.fecha_inicio,
            width=15
        )

        self.entry_inicio.grid(
            row=1,
            column=2,
            padx=5
        )

        ttk.Label(
            frame_fechas,
            text="Hasta:"
        ).grid(
            row=2,
            column=1,
            padx=5
        )

        self.entry_fin = ttk.Entry(
            frame_fechas,
            textvariable=self.fecha_fin,
            width=15
        )

        self.entry_fin.grid(
            row=2,
            column=2,
            padx=5
        )

        ttk.Label(
            frame_fechas,
            text="Formato: DD/MM/AAAA"
        ).grid(
            row=3,
            column=1,
            columnspan=2,
            sticky="w",
            padx=5,
            pady=5
        )

        # --------------------------------------------
        # Botón procesar
        # --------------------------------------------

        self.boton_procesar = ttk.Button(
            contenedor,
            text="NORMALIZAR Y GENERAR EXCEL",
            command=self.iniciar_proceso,
            state="disabled"
        )

        self.boton_procesar.pack(
            pady=20,
            ipadx=20,
            ipady=8
        )

        # --------------------------------------------
        # Progreso
        # --------------------------------------------

        self.barra = ttk.Progressbar(
            contenedor,
            variable=self.progreso,
            maximum=100
        )

        self.barra.pack(
            fill="x",
            pady=10
        )

        # --------------------------------------------
        # Estado
        # --------------------------------------------

        ttk.Label(
            contenedor,
            textvariable=self.estado,
            wraplength=800
        ).pack(
            pady=10
        )

        # --------------------------------------------
        # Detalles
        # --------------------------------------------

        detalles = ttk.LabelFrame(
            contenedor,
            text="Configuración activa",
            padding=10
        )

        detalles.pack(
            fill="both",
            expand=True,
            pady=10
        )

        texto = (
            "✓ Hoja procesada: Registro Diario\n"
            "✓ Encabezados: filas 1 y 2\n"
            "✓ Datos: desde fila 3\n"
            "✓ Columnas A y B: ignoradas\n"
            "✓ Fecha: columna C\n"
            "✓ KX: vacunador\n"
            "✓ KY: convenio\n"
            "✓ KZ: up_paiweb\n"
            "✓ LA: up_cv\n"
            "✓ Una fila por vacuna aplicada\n"
            "✓ PERSONAS + VACUNAS"
        )

        ttk.Label(
            detalles,
            text=texto,
            justify="left",
            font=("Consolas", 10)
        ).pack(
            anchor="w"
        )

        self.actualizar_controles_fecha()

    # ============================================================
    # SELECCIONAR ARCHIVO
    # ============================================================

    def seleccionar_archivo(self):

        ruta = filedialog.askopenfilename(
            title="Seleccionar Registro Diario",
            filetypes=[
                (
                    "Archivos Excel",
                    "*.xlsx *.xlsm"
                ),
                (
                    "Excel",
                    "*.xlsx"
                ),
                (
                    "Excel con macros",
                    "*.xlsm"
                ),
            ]
        )

        if not ruta:
            return

        self.archivo = ruta

        self.label_archivo.config(
            text=os.path.basename(ruta)
        )

        self.estado.set(
            "Analizando archivo..."
        )

        self.progreso.set(0)

        self.boton_procesar.config(
            state="disabled"
        )

        # --------------------------------------------
        # Análisis en segundo plano
        # --------------------------------------------

        hilo = threading.Thread(
            target=self.cargar_archivo,
            daemon=True
        )

        hilo.start()

    # ============================================================
    # CARGAR ARCHIVO
    # ============================================================

    def cargar_archivo(self):

        try:

            datos = analizar_archivo(
                self.archivo,
                self.actualizar_estado
            )

            self.datos_memoria = datos

            self.root.after(
                0,
                self.archivo_cargado,
                datos
            )

        except Exception as e:

            error = traceback.format_exc()

            self.root.after(
                0,
                self.mostrar_error,
                str(e),
                error
            )

    # ============================================================
    # ARCHIVO CARGADO
    # ============================================================

    def archivo_cargado(self, datos):

        min_fecha = datos["min_fecha"]
        max_fecha = datos["max_fecha"]

        if min_fecha and max_fecha:

            rango = (
                f"{min_fecha.strftime('%d/%m/%Y')} "
                f"→ "
                f"{max_fecha.strftime('%d/%m/%Y')}"
            )

        else:
            rango = "Sin fechas válidas"

        self.info.config(
            text=(
                f"Registros: {datos['total_filas']:,}   |   "
                f"Rango: {rango}   |   "
                f"Fechas disponibles: {len(datos['fechas']):,}"
            )
        )

        self.estado.set(
            "Archivo analizado correctamente. "
            "Los datos están en memoria."
        )

        self.progreso.set(100)

        self.boton_procesar.config(
            state="normal"
        )

        # --------------------------------------------
        # Autocompletar fechas
        # --------------------------------------------

        if min_fecha:

            self.fecha_inicio.set(
                min_fecha.strftime("%d/%m/%Y")
            )

        if max_fecha:

            self.fecha_fin.set(
                max_fecha.strftime("%d/%m/%Y")
            )

    # ============================================================
    # CONTROLES FECHA
    # ============================================================

    def actualizar_controles_fecha(self):

        modo = self.modo_fecha.get()

        if modo == "TODAS":

            self.entry_inicio.config(
                state="disabled"
            )

            self.entry_fin.config(
                state="disabled"
            )

        elif modo == "FECHA":

            self.entry_inicio.config(
                state="normal"
            )

            self.entry_fin.config(
                state="disabled"
            )

        elif modo == "RANGO":

            self.entry_inicio.config(
                state="normal"
            )

            self.entry_fin.config(
                state="normal"
            )

    # ============================================================
    # PARSEAR FECHA
    # ============================================================

    def obtener_fecha(self, texto):

        texto = texto.strip()

        if not texto:
            return None

        try:

            return datetime.strptime(
                texto,
                "%d/%m/%Y"
            ).date()

        except ValueError:

            raise Exception(
                f"Fecha inválida: {texto}\n\n"
                "Use el formato DD/MM/AAAA."
            )

    # ============================================================
    # INICIAR PROCESO
    # ============================================================

    def iniciar_proceso(self):

        if self.datos_memoria is None:
            messagebox.showwarning(
                "Atención",
                "Primero debe seleccionar un archivo."
            )

            return

        modo = self.modo_fecha.get()

        try:

            fecha_inicio = None
            fecha_fin = None

            if modo == "FECHA":

                fecha_inicio = self.obtener_fecha(
                    self.fecha_inicio.get()
                )

                fecha_fin = fecha_inicio

            elif modo == "RANGO":

                fecha_inicio = self.obtener_fecha(
                    self.fecha_inicio.get()
                )

                fecha_fin = self.obtener_fecha(
                    self.fecha_fin.get()
                )

                if fecha_inicio is None or fecha_fin is None:

                    raise Exception(
                        "Debe especificar ambas fechas."
                    )

                if fecha_inicio > fecha_fin:

                    raise Exception(
                        "La fecha inicial no puede ser "
                        "posterior a la fecha final."
                    )

            # ----------------------------------------
            # Seleccionar salida
            # ----------------------------------------

            ruta = filedialog.asksaveasfilename(
                title="Guardar archivo normalizado",
                defaultextension=".xlsx",
                filetypes=[
                    (
                        "Excel",
                        "*.xlsx"
                    )
                ],
                initialfile=(
                    "REGISTRO_NORMALIZADO.xlsx"
                )
            )

            if not ruta:
                return

            self.boton_procesar.config(
                state="disabled"
            )

            self.progreso.set(0)

            self.estado.set(
                "Procesando..."
            )

            # ----------------------------------------
            # Segundo plano
            # ----------------------------------------

            hilo = threading.Thread(
                target=self.ejecutar_proceso,
                args=(
                    modo,
                    fecha_inicio,
                    fecha_fin,
                    ruta,
                ),
                daemon=True
            )

            hilo.start()

        except Exception as e:

            messagebox.showerror(
                "Error",
                str(e)
            )

    # ============================================================
    # EJECUTAR
    # ============================================================

    def ejecutar_proceso(
        self,
        modo,
        fecha_inicio,
        fecha_fin,
        ruta
    ):

        try:

            resultado = normalizar_datos(
                self.datos_memoria,
                modo,
                fecha_inicio,
                fecha_fin,
                ruta,
                self.actualizar_estado
            )

            self.root.after(
                0,
                self.proceso_terminado,
                resultado,
                ruta
            )

        except Exception as e:

            error = traceback.format_exc()

            self.root.after(
                0,
                self.mostrar_error,
                str(e),
                error
            )

    # ============================================================
    # ACTUALIZAR ESTADO
    # ============================================================

    def actualizar_estado(self, texto):

        self.root.after(
            0,
            lambda: self.estado.set(texto)
        )

    # ============================================================
    # ERROR
    # ============================================================

    def mostrar_error(
        self,
        mensaje,
        detalle=None
    ):

        self.boton_procesar.config(
            state="normal"
        )

        self.estado.set(
            "Se produjo un error."
        )

        print("\n" + "=" * 80)
        print("ERROR")
        print("=" * 80)
        print(mensaje)

        if detalle:
            print(detalle)

        messagebox.showerror(
            "Error",
            mensaje
        )

    # ============================================================
    # TERMINADO
    # ============================================================

    def proceso_terminado(
        self,
        resultado,
        ruta
    ):

        self.progreso.set(100)

        self.estado.set(
            "Proceso terminado correctamente."
        )

        self.boton_procesar.config(
            state="normal"
        )

        personas = len(
            resultado["personas"]
        )

        vacunas = len(
            resultado["vacunas"]
        )

        registros = resultado[
            "registros"
        ]

        mensaje = (
            "PROCESO TERMINADO\n\n"
            f"Registros originales procesados: "
            f"{registros:,}\n"
            f"Personas: {personas:,}\n"
            f"Registros de vacunas: {vacunas:,}\n\n"
            f"Archivo:\n{ruta}"
        )

        messagebox.showinfo(
            "Proceso terminado",
            mensaje
        )


# ================================================================
# MAIN
# ================================================================

def main():

    root = tk.Tk()

    # --------------------------------------------
    # Estilo
    # --------------------------------------------

    try:

        estilo = ttk.Style()

        if "vista" in estilo.theme_names():
            estilo.theme_use("vista")

        elif "clam" in estilo.theme_names():
            estilo.theme_use("clam")

    except Exception:
        pass

    Aplicacion(root)

    root.mainloop()


if __name__ == "__main__":
    main()
