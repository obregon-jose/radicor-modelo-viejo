"""
Editor JSON de usuarios/medicamentos (customtkinter)

ACTUALIZACIÓN: Integración de diccionario de vacunas con normalización CUM.
- Selector de vacuna con búsqueda (código CUM, nombre, código interno).
- Estándar CUM: sin cero (20046007-1) o con cero (20046007-01), configurable.
- Validación de codTecnologiaSalud contra el diccionario de vacunas cargado.
- Botón "Normalizar CUMs" para corrección masiva en el archivo abierto.
- Carga automática de vaccines.json desde el directorio del script al iniciar.
- Autofiltro CUMs malos: muestra solo filas con CUM problemático (sin dict o formato incorrecto).

Requisitos:
  pip install customtkinter python-dateutil

Ejecutar:
  python editor_customtk.py
"""

# from __future__ import annotations

import json
import re
import os
from datetime import datetime, date
from dateutil.relativedelta import relativedelta
from typing import Any, Dict, List, Optional, Tuple
from threading import Lock
from concurrent.futures import ThreadPoolExecutor

import customtkinter as ctk
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, Toplevel, StringVar, filedialog, BooleanVar

# -----------------------
# Configuración UI y executor
# -----------------------
ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")
EXEC = ThreadPoolExecutor(max_workers=4)

# -----------------------
# Constantes
# -----------------------
AUTO_CONSTANTS = {
    "codPaisResidencia": "170",
    "codMunicipioResidencia": "76001",
    "codZonaTerritorialResidencia": "02",
    "incapacidad": "NO",
    "codPaisOrigen": "170",
    "codPrestador": "760011036801",
    "codDiagnosticoPrincipal": "Z269",
    "codDiagnosticoRelacionado": "Z762",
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

DATE_INPUT_RE = re.compile(r"^\s*(\d{1,2})[\/\-\s](\d{1,2})[\/\-\s](\d{4})\s*$")

# -----------------------
# ══════════════════════════════════════════════════════════════════
#  MÓDULO CUM / DICCIONARIO DE VACUNAS
# ══════════════════════════════════════════════════════════════════
# -----------------------

def _cum_parts(cum: str) -> Optional[Tuple[str, str]]:
    """
    Descompone un CUM en (base, sufijo_numerico).
    Elimina ceros a la izquierda del base y del sufijo para obtener
    la forma canónica mínima.
    Ejemplos:
      "20046007-1"   → ("20046007", "1")
      "20046007-01"  → ("20046007", "1")
      "020046007-1"  → ("20046007", "1")   ← cero a la izq. del base
      "20046007-1-"  → ("20046007", "1")   ← guion sobrante al final
      "20046007-2"   → ("20046007", "2")
      "20046007-02"  → ("20046007", "2")
    """
    s = cum.strip().rstrip("-").strip()
    m = re.match(r"^0*(\d+)-0*(\d+)$", s)
    if m:
        base = m.group(1)                # ya sin ceros a la izq.
        suf  = str(int(m.group(2)))      # "01" → "1", "2" → "2"
        return (base, suf)
    return None


def cum_canonical(cum: str) -> Optional[str]:
    """Forma sin cero en el sufijo: 20046007-1  (estándar sin cero)."""
    p = _cum_parts(cum)
    if p:
        return f"{p[0]}-{p[1]}"         # sufijo ya es int-string: "1", "2", etc.
    return None


def cum_with_zero(cum: str) -> Optional[str]:
    """Forma con cero en el sufijo: 20046007-01  (estándar con cero, 2 dígitos mínimo)."""
    p = _cum_parts(cum)
    if p:
        return f"{p[0]}-{p[1].zfill(2)}"  # "1" → "01", "12" → "12"
    return None


def cum_matches(stored_cum: str, dict_cum: str, use_zero: bool) -> bool:
    """
    Verifica si el CUM almacenado corresponde a la vacuna del diccionario,
    respetando el estándar seleccionado.
    use_zero=True  → el archivo debe tener formato con cero  (20046007-01)
    use_zero=False → el archivo debe tener formato sin cero  (20046007-1)
    """
    target      = cum_with_zero(dict_cum)  if use_zero else cum_canonical(dict_cum)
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
    Soporta estructura:  { "fomag_particular": [ {cum, codigo, nombre, precio}, ... ] }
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
                # tomar el primer grupo disponible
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
            return self._entries[:80]   # máximo 80 en listado inicial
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


# Instancia global del diccionario
VACCINE_DICT = VaccineDict()


# -----------------------
# Utilidades
# -----------------------
def parse_date_input(s: Optional[str]) -> Optional[str]:
    if not s or not isinstance(s, str):
        return None
    m = DATE_INPUT_RE.match(s)
    if m:
        d, mth, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            dt = date(y, mth, d)
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            return None
    try:
        dt = datetime.strptime(s.strip(), "%Y-%m-%d")
        return dt.strftime("%Y-%m-%d")
    except Exception:
        return None


def calc_age_from_ymd(ymd_str: Optional[str], ref_date: Optional[date] = None) -> Optional[int]:
    if not ymd_str:
        return None
    try:
        d = datetime.strptime(ymd_str, "%Y-%m-%d").date()
    except Exception:
        return None
    if ref_date is None:
        ref_date = date.today()
    rd = relativedelta(ref_date, d)
    return rd.years


def compact_json_dump(data: Any) -> str:
    return json.dumps(data, separators=(",", ":"), ensure_ascii=False)


def safe_int(v: Any) -> Optional[int]:
    try:
        return int(v)
    except Exception:
        return None


# -----------------------
# Validación de usuario
# -----------------------
def determine_tipo_documento_by_age(age: Optional[int]) -> Optional[str]:
    if age is None:
        return None
    if age < 8:
        return "RC"
    if 8 <= age <= 17:
        return "TI"
    return "CC"


def determine_tipo_usuario_by_age(age: Optional[int]) -> Optional[str]:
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
        elif VACCINE_DICT.loaded():
            entry = VACCINE_DICT.find_by_cum(str(code_raw))
            if entry is None:
                errors.append(f"med[{idx}].codTecnologiaSalud '{code_raw}' no está en el diccionario")
            else:
                # validar que el formato respete el estándar elegido
                expected_fmt = cum_with_zero(str(entry["cum"])) if use_zero else cum_canonical(str(entry["cum"]))
                stored_fmt   = cum_with_zero(str(code_raw))     if use_zero else cum_canonical(str(code_raw))
                if expected_fmt and stored_fmt and stored_fmt != expected_fmt:
                    errors.append(
                        f"med[{idx}].codTecnologiaSalud formato incorrecto: "
                        f"'{code_raw}' debería ser '{expected_fmt}'"
                    )
    return errors


def autofix_user(user: Dict[str, Any]):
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
        for k, v in AUTO_CONSTANTS.items():
            if k in ("cantidadMedicamento", "diasTratamiento", "consecutivo_med_default"):
                continue
            med_key = k.replace("_medico", "") if k.endswith("_medico") else k
            if med_key in m and (m[med_key] is None or m[med_key] == ""):
                m[med_key] = v
            elif med_key not in m:
                m[med_key] = v


def default_med_entry() -> Dict[str, Any]:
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


# -----------------------
# ══════════════════════════════════════════════════════════════════
#  SELECTOR DE VACUNA (nuevo diálogo)
# ══════════════════════════════════════════════════════════════════
# -----------------------

def _show_vaccine_selector(parent_widget, use_zero: bool) -> Optional[Dict[str, Any]]:
    """
    Muestra un buscador de vacunas del diccionario cargado.
    Devuelve la entrada seleccionada o None si se cancela.
    """
    if not VACCINE_DICT.loaded():
        return None

    result: Dict[str, Any] = {}
    dlg = Toplevel(parent_widget)
    dlg.title("Seleccionar vacuna del diccionario")
    dlg.geometry("620x420")
    dlg.resizable(True, True)
    dlg.grab_set()

    # Búsqueda
    top = ctk.CTkFrame(dlg)
    top.pack(fill="x", padx=12, pady=(12, 4))
    ctk.CTkLabel(top, text="Buscar:", font=ctk.CTkFont(size=12)).pack(side="left", padx=(0, 6))
    search_var = StringVar()
    search_entry = ctk.CTkEntry(top, textvariable=search_var, width=360,
                                placeholder_text="CUM, código interno o nombre...")
    search_entry.pack(side="left", fill="x", expand=True)

    # Tabla
    cols = ("cum_display", "codigo", "nombre", "precio")
    col_labels = {"cum_display": "CUM (estándar)", "codigo": "Código", "nombre": "Nombre", "precio": "Precio"}
    tree = ttk.Treeview(dlg, columns=cols, show="headings", selectmode="browse", height=14)
    for c in cols:
        tree.heading(c, text=col_labels[c])
    tree.column("cum_display", width=130, anchor="w")
    tree.column("codigo", width=70, anchor="center")
    tree.column("nombre", width=260, anchor="w", stretch=True)
    tree.column("precio", width=90, anchor="e")

    vsb = ttk.Scrollbar(dlg, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=vsb.set)
    tree.pack(fill="both", expand=True, padx=12, side="left")
    vsb.pack(side="right", fill="y", pady=(0, 48), padx=(0, 12))

    # Llenar tabla
    def _fill(query: str = ""):
        tree.delete(*tree.get_children())
        for e in VACCINE_DICT.search(query):
            raw_cum = str(e.get("cum", ""))
            display_cum = cum_with_zero(raw_cum) if use_zero else cum_canonical(raw_cum)
            tree.insert("", "end", values=(
                display_cum or raw_cum,
                str(e.get("codigo", "")),
                str(e.get("nombre", "")),
                f"${e.get('precio', 0):,}"
            ))

    _fill()

    def _on_search(*_):
        _fill(search_var.get())

    search_var.trace_add("write", _on_search)

    # Botones
    btn_row = ctk.CTkFrame(dlg, fg_color="transparent")
    btn_row.pack(fill="x", padx=12, pady=8, side="bottom")

    def _on_select():
        sel = tree.selection()
        if not sel:
            messagebox.showinfo("Seleccionar", "Seleccione una vacuna.", parent=dlg)
            return
        row_vals = tree.item(sel[0], "values")
        # Buscar la entrada real en el diccionario por el CUM mostrado
        entry = VACCINE_DICT.find_by_cum(row_vals[0])
        if entry:
            result["entry"] = entry
        dlg.destroy()

    def _on_cancel():
        dlg.destroy()

    ctk.CTkButton(btn_row, text="Seleccionar", width=120, command=_on_select).pack(side="left", padx=(0, 8))
    ctk.CTkButton(btn_row, text="Cancelar", width=90, command=_on_cancel).pack(side="left")
    tree.bind("<Double-1>", lambda e: _on_select())
    dlg.bind("<Escape>", lambda e: _on_cancel())

    # Centrar
    parent_widget.update_idletasks()
    dlg.update_idletasks()
    x = parent_widget.winfo_x() + (parent_widget.winfo_width()  - dlg.winfo_width())  // 2
    y = parent_widget.winfo_y() + (parent_widget.winfo_height() - dlg.winfo_height()) // 2
    dlg.geometry(f"+{x}+{y}")

    parent_widget.wait_window(dlg)
    return result.get("entry")


# -----------------------
# Formulario biológico (ACTUALIZADO)
# -----------------------
def _show_vaccine_form(parent_widget, result: Dict[str, Any],
                       title: str = "Registrar biológico",
                       prefill: Optional[Dict[str, Any]] = None,
                       use_zero: bool = False):
    """
    Diálogo con 4 campos obligatorios + botón para seleccionar del diccionario.
    Si el diccionario está cargado, al seleccionar una vacuna rellena CUM, nombre y precio.
    """
    pf = prefill or {}
    dlg = Toplevel(parent_widget)
    dlg.title(title)
    dlg.resizable(False, False)
    dlg.grab_set()

    fields_def = [
        ("Código CUM *",               "codTecnologiaSalud", str(pf.get("codTecnologiaSalud") or "")),
        ("Fecha dispensación *",        "fechaDispensAdmon",  str(pf.get("fechaDispensAdmon")  or datetime.now().strftime("%Y-%m-%d %H:%M"))),
        ("Valor unitario (VR Unit) *",  "vrUnitMedicamento",  str(pf.get("vrUnitMedicamento")  or "0")),
        ("Valor servicio (VR Serv.) *", "vrServicio",         str(pf.get("vrServicio")          or "0")),
    ]

    entries: Dict[str, ctk.CTkEntry] = {}
    frm = ctk.CTkFrame(dlg)
    frm.pack(padx=20, pady=16, fill="both", expand=True)
    frm.grid_columnconfigure(1, weight=1)

    # Fila 0: CUM + botón selector
    ctk.CTkLabel(frm, text=fields_def[0][0], anchor="w",
                 font=ctk.CTkFont(size=12)).grid(row=0, column=0, sticky="w", padx=(0, 14), pady=7)
    cum_frame = ctk.CTkFrame(frm, fg_color="transparent")
    cum_frame.grid(row=0, column=1, sticky="ew", pady=7)
    cum_frame.grid_columnconfigure(0, weight=1)
    e_cum = ctk.CTkEntry(cum_frame, width=200, font=ctk.CTkFont(size=12))
    e_cum.insert(0, fields_def[0][2])
    e_cum.grid(row=0, column=0, sticky="ew", padx=(0, 6))
    entries["codTecnologiaSalud"] = e_cum

    # Etiqueta del nombre de vacuna (se rellena al seleccionar del diccionario)
    nom_var = StringVar(value=str(pf.get("nomTecnologiaSalud") or ""))
    nom_lbl = ctk.CTkLabel(frm, textvariable=nom_var, anchor="w",
                           font=ctk.CTkFont(size=11), text_color="gray60")
    nom_lbl.grid(row=1, column=0, columnspan=2, sticky="w", padx=(0, 0), pady=(0, 4))

    def _on_select_from_dict():
        entry = _show_vaccine_selector(dlg, use_zero)
        if not entry:
            return
        raw_cum = str(entry.get("cum", ""))
        display_cum = cum_with_zero(raw_cum) if use_zero else cum_canonical(raw_cum)
        e_cum.delete(0, "end")
        e_cum.insert(0, display_cum or raw_cum)
        nom_var.set(str(entry.get("nombre", "")))
        # Autorellenar precio si vrUnitMedicamento y vrServicio están en 0
        precio = entry.get("precio")
        if precio is not None:
            for key in ("vrUnitMedicamento", "vrServicio"):
                current = entries[key].get().strip()
                if current in ("", "0"):
                    entries[key].delete(0, "end")
                    entries[key].insert(0, str(precio))

    btn_dict = ctk.CTkButton(cum_frame, text="📋 Dict.", width=80,
                             font=ctk.CTkFont(size=11),
                             state="normal" if VACCINE_DICT.loaded() else "disabled",
                             command=_on_select_from_dict)
    btn_dict.grid(row=0, column=1, sticky="w")

    # Resto de campos (fila 2 en adelante — la fila 1 es nom_lbl)
    for i, (label, key, default) in enumerate(fields_def[1:], start=2):
        ctk.CTkLabel(frm, text=label, anchor="w",
                     font=ctk.CTkFont(size=12)).grid(
            row=i, column=0, sticky="w", padx=(0, 14), pady=7)
        e = ctk.CTkEntry(frm, width=260, font=ctk.CTkFont(size=12))
        e.insert(0, default)
        e.grid(row=i, column=1, sticky="ew", pady=7)
        entries[key] = e

    def _on_accept():
        cod   = entries["codTecnologiaSalud"].get().strip()
        fecha = entries["fechaDispensAdmon"].get().strip()
        vru   = entries["vrUnitMedicamento"].get().strip()
        vrs   = entries["vrServicio"].get().strip()

        if not cod or not fecha or not vru or not vrs:
            messagebox.showwarning("Campos requeridos",
                "Todos los campos son obligatorios.", parent=dlg)
            return
        try:
            vru_int = int(vru)
            vrs_int = int(vrs)
        except ValueError:
            messagebox.showwarning("Valor inválido",
                "VR Unit y VR Serv. deben ser números enteros.", parent=dlg)
            return
        if vru_int <= 0 or vrs_int <= 0:
            messagebox.showwarning("Valor inválido",
                "VR Unit y VR Serv. deben ser mayores que cero.", parent=dlg)
            return
        if vru_int != vrs_int:
            if not messagebox.askyesno("Confirmar desajuste VR",
                    f"VR Unit ({vru_int}) y VR Serv. ({vrs_int}) no coinciden.\n¿Continuar de todas formas?",
                    parent=dlg):
                return

        # Validar CUM contra diccionario si está cargado
        if VACCINE_DICT.loaded():
            entry = VACCINE_DICT.find_by_cum(cod)
            if entry is None:
                if not messagebox.askyesno(
                        "CUM no encontrado",
                        f"El CUM '{cod}' no está en el diccionario de vacunas.\n"
                        "¿Desea continuar de todas formas?",
                        parent=dlg):
                    return
            else:
                # normalizar al estándar
                normed = cum_with_zero(cod) if use_zero else cum_canonical(cod)
                if normed and normed != cod:
                    if messagebox.askyesno(
                            "Normalizar CUM",
                            f"El CUM '{cod}' se normalizará a '{normed}' según el estándar "
                            f"({'con cero' if use_zero else 'sin cero'}).\n¿Aplicar?",
                            parent=dlg):
                        cod = normed

        result["med"] = {
            "codTecnologiaSalud": cod,
            # "nomTecnologiaSalud": nom_var.get() or None,
            "fechaDispensAdmon":  fecha,
            "vrUnitMedicamento":  vru_int,
            "vrServicio":         vrs_int,
        }
        dlg.destroy()

    def _on_cancel():
        dlg.destroy()

    btn_row = ctk.CTkFrame(dlg, fg_color="transparent")
    btn_row.pack(padx=20, pady=(0, 16), fill="x")
    ctk.CTkButton(btn_row, text="Guardar vacuna", width=130,
                  command=_on_accept).pack(side="left", padx=(0, 8))
    ctk.CTkButton(btn_row, text="Cancelar", width=90,
                  command=_on_cancel).pack(side="left")

    dlg.bind("<Return>", lambda e: _on_accept())
    dlg.bind("<Escape>", lambda e: _on_cancel())

    parent_widget.update_idletasks()
    dlg.update_idletasks()
    x = parent_widget.winfo_x() + (parent_widget.winfo_width()  - dlg.winfo_width())  // 2
    y = parent_widget.winfo_y() + (parent_widget.winfo_height() - dlg.winfo_height()) // 2
    dlg.geometry(f"+{x}+{y}")
    parent_widget.wait_window(dlg)


# -----------------------
# Ventana medicamentos
# -----------------------
class MedsWindow(Toplevel):
    def __init__(self, parent_editor: "JsonEditor", user: Dict[str, Any]):
        super().__init__(parent_editor)
        self.parent_editor = parent_editor
        self.user = user
        self.title(f"Medicamentos - Usuario {self.user.get('numDocumentoIdentificacion','')}")
        parent_w = parent_editor.winfo_width() or 900
        parent_h = parent_editor.winfo_height() or 480
        self.geometry(f"{int(parent_w*0.9)}x{int(parent_h*0.9)}")
        self.minsize(640, 360)
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._autosave_timer: Optional[int] = None
        self._setup_ui()
        self.load_meds()

    def _setup_ui(self):
        frm = ctk.CTkFrame(self)
        frm.pack(fill="both", expand=True, padx=8, pady=8)
        top = ctk.CTkFrame(frm)
        top.pack(fill="x", pady=(0, 6))
        ctk.CTkButton(top, text="Añadir",   width=90, command=self.add_med).pack(side="left", padx=4)
        ctk.CTkButton(top, text="Eliminar", width=90, command=self.remove_med).pack(side="left", padx=4)

        cols = ("consecutivo", "codTecnologiaSalud", "nomTecnologiaSalud", "fechaDispensAdmon",
                "cantidadMedicamento", "vrUnitMedicamento", "vrServicio")
        self.tree = ttk.Treeview(frm, columns=cols, show="headings", selectmode="browse")
        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=120, anchor="w", stretch=True)
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<Double-1>", self._on_double_click)
        self.status_var = StringVar(value="Medicamentos")
        ctk.CTkLabel(frm, textvariable=self.status_var).pack(side="left", pady=6)
        self.tree.bind("<Configure>", lambda e: self._adjust_columns())

    def _adjust_columns(self):
        try:
            total = max(self.tree.winfo_width(), 200)
            counts = len(self.tree["columns"])
            base = int(total / counts)
            for c in self.tree["columns"]:
                self.tree.column(c, width=base)
        except Exception:
            pass

    def load_meds(self):
        meds = self.user.get("servicios", {}).get("medicamentos", [])
        self.tree.delete(*self.tree.get_children())
        for m in meds:
            vals = (
                str(m.get("consecutivo", "")),
                str(m.get("codTecnologiaSalud", "")),
                str(m.get("nomTecnologiaSalud", "") or ""),
                str(m.get("fechaDispensAdmon", "")),
                str(m.get("cantidadMedicamento", "")),
                str(m.get("vrUnitMedicamento", "")),
                str(m.get("vrServicio", ""))
            )
            self.tree.insert("", "end", values=vals)

    def add_med(self):
        result: Dict[str, Any] = {}
        _show_vaccine_form(self, result, use_zero=self.parent_editor.use_zero_var.get())
        if not result:
            return
        self.parent_editor.push_history("add_med")
        meds = self.user.setdefault("servicios", {}).setdefault("medicamentos", [])
        maxc = max((m.get("consecutivo", 0) for m in meds), default=0)
        new = default_med_entry()
        new.update(result["med"])
        new["consecutivo"] = maxc + 1
        meds.append(new)
        self.load_meds()
        self.parent_editor.refresh_users_table()
        self._schedule_autosave()

    def remove_med(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Eliminar", "Seleccione un medicamento primero.", parent=self)
            return
        idx = list(self.tree.get_children()).index(sel[0])
        meds = self.user.setdefault("servicios", {}).setdefault("medicamentos", [])
        if len(meds) <= 1:
            messagebox.showwarning("Operación bloqueada",
                "Un usuario debe tener al menos 1 medicamento.", parent=self)
            return
        if not messagebox.askyesno("Eliminar",
                f"Eliminar medicamento consecutivo {meds[idx].get('consecutivo')}?", parent=self):
            return
        self.parent_editor.push_history("remove_med")
        meds.pop(idx)
        for i, m in enumerate(meds, start=1):
            m["consecutivo"] = i
        self.load_meds()
        self.parent_editor.refresh_users_table()
        self._schedule_autosave()

    def _on_double_click(self, event):
        item = self.tree.identify_row(event.y)
        col  = self.tree.identify_column(event.x)
        if not item or not col:
            return
        col_idx = int(col.replace("#", "")) - 1
        editable_idxs = {1, 3, 4}
        if col_idx not in editable_idxs:
            return
        current = self.tree.item(item, "values")[col_idx]
        new = simpledialog.askstring("Editar", "Nuevo valor:", initialvalue=current, parent=self)
        if new is None:
            return
        meds = self.user.setdefault("servicios", {}).setdefault("medicamentos", [])
        row_idx = list(self.tree.get_children()).index(item)
        if row_idx >= len(meds):
            return
        self.parent_editor.push_history("edit_med")
        m = meds[row_idx]
        key_map = {1: "codTecnologiaSalud", 3: "fechaDispensAdmon", 4: "cantidadMedicamento"}
        key = key_map[col_idx]
        if key == "fechaDispensAdmon":
            m[key] = new
        elif key == "cantidadMedicamento":
            try:
                m[key] = int(new)
            except Exception:
                m[key] = new
        else:
            m[key] = new
        self.load_meds()
        self.parent_editor.refresh_users_table()
        self._schedule_autosave()

    def _schedule_autosave(self):
        self.status_var.set("Guardado automático pendiente...")
        self.parent_editor.schedule_autosave()
        if self._autosave_timer:
            try:
                self.after_cancel(self._autosave_timer)
            except Exception:
                pass
        self._autosave_timer = self.after(1200, self._do_autosave)

    def _do_autosave(self):
        self.status_var.set("Guardado automático (medicamentos)")
        self._autosave_timer = None

    def _on_close(self):
        self.destroy()


# -----------------------
# ══════════════════════════════════════════════════════════════════
#  NORMALIZACIÓN MASIVA DE CUMs
# ══════════════════════════════════════════════════════════════════
# -----------------------

def normalize_all_cums(data: Dict[str, Any], use_zero: bool) -> Tuple[int, int, List[str]]:
    """
    Recorre todos los medicamentos y normaliza codTecnologiaSalud al estándar elegido.
    Devuelve (total_revisados, total_cambiados, lista_de_cambios).
    Solo normaliza los que estén en el diccionario (si está cargado).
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

            if VACCINE_DICT.loaded():
                entry = VACCINE_DICT.find_by_cum(raw)
                if entry is None:
                    log.append(f"  [SKIP] doc={doc} CUM='{raw}' → no encontrado en diccionario")
                    continue
                # usar el CUM del diccionario como referencia
                ref_cum = str(entry["cum"])
            else:
                ref_cum = raw  # sin diccionario, normalizar sobre sí mismo

            normed = cum_with_zero(ref_cum) if use_zero else cum_canonical(ref_cum)
            if normed is None:
                log.append(f"  [ERROR] doc={doc} CUM='{raw}' → no se pudo parsear")
                continue

            # comparar la versión normalizada del raw con normed
            raw_normed = cum_with_zero(raw) if use_zero else cum_canonical(raw)
            if raw_normed != normed or raw != normed:
                old = raw
                m["codTecnologiaSalud"] = normed
                cambiados += 1
                log.append(f"  [OK] doc={doc} '{old}' → '{normed}'")

    return revisados, cambiados, log


# -----------------------
# Editor principal
# -----------------------
class JsonEditor(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Editor JSON - Usuarios / Medicamentos")
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        try:
            w = int(sw * 0.9)
            h = int(sh * 0.85)
            self.geometry(f"{w}x{h}")
            self.minsize(900, 560)
        except Exception:
            self.geometry("1020x700")
            self.minsize(900, 560)

        self.json_path: Optional[str] = None
        self.data: Dict[str, Any] = {}
        self.open_meds_windows: Dict[str, MedsWindow] = {}

        self._in_memory_audit: Dict[str, List[Dict[str, Any]]] = {}
        self._change_counter: int = 0

        self._save_lock = Lock()
        self._autosave_after_id: Optional[int] = None

        self._history: List[str] = []
        self._history_limit = 100
        self._history_lock = Lock()

        self._filter_var = StringVar()
        self._filter_debounce = None

        # Estándar CUM: True = con cero (20046007-01), False = sin cero (20046007-1)
        self.use_zero_var = BooleanVar(value=False)

        # Autofiltro CUMs malos (análogo al autofiltro de duplicados)
        self._filter_bad_cum = False   # se activa automáticamente cuando hay CUMs problemáticos

        self._setup_ui()

        self.bind_all("<Control-o>", lambda e: self.on_open_json())
        self.bind_all("<Control-s>", lambda e: self.on_save_now())
        self.bind_all("<Control-z>", lambda e: self.on_undo())

        # Carga automática de vaccines.json junto al script
        self.after(100, self._autoload_vaccine_dict)

    # -----------------------
    # UI setup
    # -----------------------
    def _setup_ui(self):
        # ── HEADER ───────────────────────────────────────────────────────────
        header = ctk.CTkFrame(self)
        header.pack(fill="x", padx=8, pady=(8, 4))

        # — Fila 0: estadísticas —
        row0 = ctk.CTkFrame(header, fg_color="transparent")
        row0.pack(fill="x", padx=8, pady=(6, 2))

        self.users_label_var    = StringVar(value="Pacientes: 0")
        self.vaccines_label_var = StringVar(value="Vacunas: 0")
        self.total_label_var    = StringVar(value="Total Facturado: $0")
        self.mismatch_label_var = StringVar(value="Desajustes VR: 0")
        self.dict_label_var     = StringVar(value="Diccionario: no cargado")

        lbl_kw = {"font": ctk.CTkFont(size=12), "anchor": "w"}
        ctk.CTkLabel(row0, textvariable=self.users_label_var,    **lbl_kw).grid(row=0, column=0, padx=(0, 20), sticky="w")
        ctk.CTkLabel(row0, textvariable=self.vaccines_label_var, **lbl_kw).grid(row=0, column=1, padx=(0, 20), sticky="w")
        ctk.CTkLabel(row0, textvariable=self.total_label_var,    **lbl_kw).grid(row=0, column=2, padx=(0, 20), sticky="w")
        ctk.CTkLabel(row0, textvariable=self.mismatch_label_var, **lbl_kw).grid(row=0, column=3, padx=(0, 20), sticky="w")
        ctk.CTkLabel(row0, textvariable=self.dict_label_var,
                     font=ctk.CTkFont(size=12), anchor="w",
                     text_color="gray60").grid(row=0, column=4, padx=(0, 0), sticky="w")

        # — Fila 1: Archivo · Datos —
        row1 = ctk.CTkFrame(header, fg_color="transparent")
        row1.pack(fill="x", padx=8, pady=(2, 1))

        c = 0
        self._hbtn(row1, "Abrir",    c, self.on_open_json); c += 1
        self._hbtn(row1, "Guardar",  c, self.on_save_now);  c += 1
        self._hbtn(row1, "Deshacer", c, self.on_undo);      c += 1
        self._vsep(row1, c);                                  c += 1
        self._hbtn(row1, "Validar",  c, self.on_validate);   c += 1
        self._hbtn(row1, "Auto-Fix", c, self.on_autofix);    c += 1

        # — Fila 2: Pacientes · Diccionario CUM · Filtro —
        row2 = ctk.CTkFrame(header, fg_color="transparent")
        row2.pack(fill="x", padx=8, pady=(1, 6))
        row2.grid_columnconfigure(9, weight=1)

        c = 0
        self._hbtn(row2, "Medicamentos",  c, self.on_open_meds_panel); c += 1
        self._hbtn(row2, "Nuevo usuario", c, self.add_user);            c += 1
        self._hbtn(row2, "Eliminar",      c, self.remove_user);         c += 1
        self._vsep(row2, c);                                             c += 1

        # ── CUM: Diccionario + Normalizar + Estándar ──────────────────────
        self._hbtn(row2, "📂 Diccionario", c, self.on_load_dict);        c += 1
        self._hbtn(row2, "🔧 Normalizar CUMs", c, self.on_normalize_cums); c += 1

        # Botón autofiltro CUMs malos (toggling, visible siempre pero activo solo si hay malos)
        self._bad_cum_btn = ctk.CTkButton(
            row2, text="⚠ Ver CUMs malos", height=28,
            font=ctk.CTkFont(size=12), corner_radius=6,
            fg_color="gray40", hover_color="gray30",
            command=self._toggle_bad_cum_filter
        )
        self._bad_cum_btn.grid(row=0, column=c, padx=3, pady=2, sticky="w"); c += 1

        # Selector de estándar
        ctk.CTkLabel(row2, text="Estándar CUM:", font=ctk.CTkFont(size=12)).grid(
            row=0, column=c, padx=(8, 4), sticky="w"); c += 1
        seg = ctk.CTkSegmentedButton(
            row2,
            values=["Sin cero  (-1)", "Con cero  (-01)"],
            font=ctk.CTkFont(size=11),
            command=self._on_cum_standard_changed
        )
        seg.set("Sin cero  (-1)")
        seg.grid(row=0, column=c, padx=(0, 8), sticky="w"); c += 1

        self._vsep(row2, c); c += 1
        ctk.CTkLabel(row2, text="Filtrar:", font=ctk.CTkFont(size=12)).grid(
            row=0, column=c, padx=(0, 4), sticky="w"); c += 1
        filter_entry = ctk.CTkEntry(
            row2, placeholder_text="Nº documento...",
            textvariable=self._filter_var, height=28,
            font=ctk.CTkFont(size=12)
        )
        filter_entry.bind("<KeyRelease>", self._on_filter_key)
        filter_entry.grid(row=0, column=c, sticky="ew", padx=(0, 0))

        # ── TABLA USUARIOS ───────────────────────────────────────────────────
        users_frame = ctk.CTkFrame(self)
        users_frame.pack(fill="both", expand=True, padx=8, pady=(4, 4))

        col_map = {
            "consecutivo":                 ("#",           50),
            "numDocumentoIdentificacion":   ("Nº Documento", 150),
            "fechaNacimiento":              ("Fecha Nac.",   110),
            "codSexo":                      ("Sexo",          55),
            "tipoDocumentoIdentificacion":  ("Tipo Doc.",     90),
            "tipoUsuario":                  ("Tipo Usuario",  90),
            "vacunas":                      ("Vacunas",       70),
            "cum_status":                   ("CUM Status",   110),
        }
        cols = list(col_map.keys())
        self.users_tree = ttk.Treeview(users_frame, columns=cols, show="headings", selectmode="browse")
        for col_key in cols:
            label, width = col_map[col_key]
            self.users_tree.heading(col_key, text=label)
            self.users_tree.column(col_key, width=width, anchor="w", stretch=True)
        self.users_tree.pack(fill="both", expand=True, side="left")
        vsb = ttk.Scrollbar(users_frame, orient="vertical", command=self.users_tree.yview)
        vsb.pack(side="right", fill="y")
        self.users_tree.configure(yscrollcommand=vsb.set)
        self.users_tree.bind("<Double-1>", self._on_user_double_click)
        self.users_tree.bind("<Configure>", lambda e: self._adjust_user_columns())

        # Tags de color — solo para CUMs malos; los buenos no tienen color
        self.users_tree.tag_configure("dup",         background="#fff59d")
        self.users_tree.tag_configure("cum_warn",    foreground="#e65100")   # formato incorrecto
        self.users_tree.tag_configure("cum_missing", foreground="#b71c1c")   # no en diccionario

        # ── BARRA DE ESTADO ──────────────────────────────────────────────────
        self.status_var = StringVar(value="Listo  ·  Ctrl+O para abrir un archivo")
        ctk.CTkLabel(
            self, textvariable=self.status_var, anchor="w",
            font=ctk.CTkFont(size=11), text_color="gray60"
        ).pack(fill="x", padx=10, pady=(0, 6))

        self.refresh_users_table()

    def _hbtn(self, parent, text: str, col: int, command,
              state: str = "normal") -> ctk.CTkButton:
        btn = ctk.CTkButton(
            parent, text=text, height=28,
            font=ctk.CTkFont(size=12),
            corner_radius=6, command=command, state=state
        )
        btn.grid(row=0, column=col, padx=3, pady=2, sticky="w")
        return btn

    def _vsep(self, parent, col: int):
        ctk.CTkFrame(parent, width=1, height=22, fg_color="gray50").grid(
            row=0, column=col, padx=6, pady=3, sticky="ns"
        )

    def _adjust_user_columns(self):
        try:
            total = max(self.users_tree.winfo_width(), 200)
            counts = len(self.users_tree["columns"])
            base = int(total / counts)
            for c in self.users_tree["columns"]:
                self.users_tree.column(c, width=base)
        except Exception:
            pass

    def _on_cum_standard_changed(self, value: str):
        self.use_zero_var.set("Con cero" in value)
        self.refresh_users_table()

    # -----------------------
    # Cargar diccionario de vacunas
    # -----------------------
    def on_load_dict(self):
        path = filedialog.askopenfilename(
            title="Abrir diccionario de vacunas (JSON)",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        if not path:
            return

        # Si hay múltiples grupos, preguntar cuál
        groups = VACCINE_DICT.groups_in_file(path)
        chosen_group: Optional[str] = None
        if len(groups) > 1:
            dlg = Toplevel(self)
            dlg.title("Seleccionar grupo")
            dlg.resizable(False, False)
            dlg.grab_set()
            selected = StringVar(value=groups[0])
            ctk.CTkLabel(dlg, text="El diccionario tiene varios grupos.\nSeleccione uno:",
                         font=ctk.CTkFont(size=12)).pack(padx=20, pady=(16, 8))
            for g in groups:
                ctk.CTkRadioButton(dlg, text=g, variable=selected, value=g).pack(anchor="w", padx=24, pady=3)
            btn_r = ctk.CTkFrame(dlg, fg_color="transparent")
            btn_r.pack(pady=12)
            def _pick():
                nonlocal chosen_group
                chosen_group = selected.get()
                dlg.destroy()
            ctk.CTkButton(btn_r, text="Aceptar", width=100, command=_pick).pack(side="left", padx=8)
            ctk.CTkButton(btn_r, text="Cancelar", width=90,
                          command=dlg.destroy).pack(side="left")
            self.wait_window(dlg)
            if chosen_group is None:
                return
        elif len(groups) == 1:
            chosen_group = groups[0]

        ok, msg = VACCINE_DICT.load(path, chosen_group)
        if ok:
            self.dict_label_var.set(f"Diccionario: {os.path.basename(path)} · {msg}")
            self.status_var.set(f"Diccionario cargado: {msg}")
            self.refresh_users_table()
        else:
            messagebox.showerror("Error cargando diccionario", msg, parent=self)

    def _autoload_vaccine_dict(self):
        """Carga vaccines.json automáticamente desde el mismo directorio del script."""
        script_dir = os.path.dirname(os.path.abspath(__file__))
        auto_path = os.path.join(script_dir, "vaccines.json")
        if not os.path.isfile(auto_path):
            return  # no existe, sin aviso — es opcional
        groups = VACCINE_DICT.groups_in_file(auto_path)
        chosen_group = groups[0] if groups else None
        ok, msg = VACCINE_DICT.load(auto_path, chosen_group)
        if ok:
            self.dict_label_var.set(f"Diccionario: vaccines.json · {msg}")
            self.status_var.set(f"vaccines.json cargado automáticamente: {msg}")
            self.refresh_users_table()

    # -----------------------
    # CUMs malos: set y filtro toggle
    # -----------------------
    def get_bad_cum_set(self) -> set:
        """
        Devuelve el conjunto de numDocumentoIdentificacion de usuarios
        que tienen AL MENOS un medicamento con CUM ausente, no encontrado
        en el diccionario, o con formato incorrecto respecto al estándar.
        Si el diccionario no está cargado, devuelve conjunto vacío.
        """
        if not VACCINE_DICT.loaded():
            return set()
        bad: set = set()
        use_zero = self.use_zero_var.get()
        for u in self.data.get("usuarios", []):
            doc = str(u.get("numDocumentoIdentificacion") or "").strip()
            for m in u.get("servicios", {}).get("medicamentos", []):
                raw = str(m.get("codTecnologiaSalud") or "").strip()
                if not raw:
                    bad.add(doc); break
                entry = VACCINE_DICT.find_by_cum(raw)
                if entry is None:
                    bad.add(doc); break
                # verificar formato
                normed = cum_with_zero(raw) if use_zero else cum_canonical(raw)
                ref    = cum_with_zero(str(entry["cum"])) if use_zero else cum_canonical(str(entry["cum"]))
                if normed != ref:
                    bad.add(doc); break
        return bad

    def _toggle_bad_cum_filter(self):
        self._filter_bad_cum = not self._filter_bad_cum
        if self._filter_bad_cum:
            self._bad_cum_btn.configure(fg_color="#c62828", hover_color="#b71c1c",
                                        text="⚠ CUMs malos  ✕")
        else:
            self._bad_cum_btn.configure(fg_color="gray40", hover_color="gray30",
                                        text="⚠ Ver CUMs malos")
        self.refresh_users_table()

    # -----------------------
    # Normalización masiva de CUMs
    # -----------------------
    def on_normalize_cums(self):
        if not self.data:
            messagebox.showinfo("Normalizar CUMs", "Abra un archivo JSON primero.", parent=self)
            return
        if not VACCINE_DICT.loaded():
            if not messagebox.askyesno(
                    "Sin diccionario",
                    "No hay diccionario de vacunas cargado.\n"
                    "Se normalizará el formato de todos los CUMs existentes sin validar contra el diccionario.\n"
                    "¿Continuar?", parent=self):
                return

        use_zero = self.use_zero_var.get()
        std_label = "con cero (20046007-01)" if use_zero else "sin cero (20046007-1)"

        if not messagebox.askyesno(
                "Normalizar CUMs masivamente",
                f"Se normalizarán todos los codTecnologiaSalud al estándar: {std_label}\n\n"
                "Variantes corregidas automáticamente:\n"
                "  020046007-1  →  estándar\n"
                "  20046007-1-  →  estándar\n"
                "  20046007-01  ↔  20046007-1  (según selección)\n\n"
                "¿Desea continuar?", parent=self):
            return

        self.push_history("normalize_cums")
        revisados, cambiados, log = normalize_all_cums(self.data, use_zero)

        # Mostrar reporte
        dlg = Toplevel(self)
        dlg.title("Resultado normalización CUMs")
        dlg.geometry("700x460")
        frm = ttk.Frame(dlg)
        frm.pack(fill="both", expand=True, padx=8, pady=8)

        summary = (
            f"Estándar aplicado: {std_label}\n"
            f"Medicamentos revisados: {revisados}\n"
            f"CUMs normalizados: {cambiados}\n"
            f"Sin cambios: {revisados - cambiados}\n"
            f"{'─'*60}\n"
        )
        t = tk.Text(frm, wrap="word", font=("Courier", 10))
        t.insert("1.0", summary + "\n".join(log) if log else summary + "(sin cambios)")
        t.config(state="disabled")
        t.pack(fill="both", expand=True)

        btn_close = ctk.CTkButton(dlg, text="Cerrar", width=90, command=dlg.destroy)
        btn_close.pack(pady=8)

        self.refresh_users_table()
        self.schedule_autosave()
        self.status_var.set(f"CUMs normalizados: {cambiados} de {revisados} revisados.")

    # -----------------------
    # Stats
    # -----------------------
    def _calculate_stats(self) -> Tuple[int, int, int, int]:
        users = self.data.get("usuarios", [])
        users_count = len(users)
        vaccs_applied = 0
        total_billed = 0
        mismatch = 0
        for u in users:
            meds = u.get("servicios", {}).get("medicamentos", [])
            for m in meds:
                cod = str(m.get("codTecnologiaSalud") or "").strip()
                if cod:
                    vaccs_applied += 1
                vr_serv = safe_int(m.get("vrServicio"))
                if vr_serv is not None:
                    total_billed += vr_serv
                vr_unit = safe_int(m.get("vrUnitMedicamento"))
                if vr_serv is not None and vr_unit is not None and vr_serv != vr_unit:
                    mismatch += 1
        return users_count, vaccs_applied, total_billed, mismatch

    def _update_header_stats(self):
        users_count, vaccs_applied, total_billed, mismatch = self._calculate_stats()
        self.users_label_var.set(f"Pacientes: {users_count}")
        self.vaccines_label_var.set(f"Vacunas: {vaccs_applied}")
        self.total_label_var.set(f"Total facturado: ${total_billed:,}")
        self.mismatch_label_var.set(f"{'⚠ Desajustes VR: ' + str(mismatch) if mismatch > 0 else ''}")
        if mismatch > 0:
            self.status_var.set(f"Atención: {mismatch} desajuste(s) entre vrServicio y vrUnitMedicamento.")

    # -----------------------
    # CUM Status por usuario
    # -----------------------
    def _cum_status_for_user(self, user: Dict[str, Any]) -> str:
        """Devuelve resumen del estado CUM para la columna de la tabla."""
        if not VACCINE_DICT.loaded():
            return ""
        meds = user.get("servicios", {}).get("medicamentos", [])
        if not meds:
            return "sin meds"
        ok = 0
        warn = 0
        missing = 0
        use_zero = self.use_zero_var.get()
        for m in meds:
            raw = str(m.get("codTecnologiaSalud") or "").strip()
            if not raw:
                missing += 1
                continue
            entry = VACCINE_DICT.find_by_cum(raw)
            if entry is None:
                missing += 1
            else:
                normed = cum_with_zero(raw) if use_zero else cum_canonical(raw)
                ref    = cum_with_zero(str(entry["cum"])) if use_zero else cum_canonical(str(entry["cum"]))
                if normed == ref:
                    ok += 1
                else:
                    warn += 1
        parts = []
        if warn:    parts.append(f"≈{warn} formato")
        if missing: parts.append(f"✗{missing} no hallado")
        return " ".join(parts)   # vacío = todo OK (sin color, sin texto)

    # -----------------------
    # Historial undo
    # -----------------------
    def push_history(self, reason: Optional[str] = None):
        try:
            snap = compact_json_dump(self.data)
        except Exception:
            try:
                snap = json.dumps(self.data, default=str)
            except Exception:
                return
        with self._history_lock:
            if self._history and self._history[-1] == snap:
                return
            self._history.append(snap)
            if len(self._history) > self._history_limit:
                self._history.pop(0)

    def on_undo(self, event=None):
        with self._history_lock:
            if not self._history:
                messagebox.showinfo("Regresar", "No hay cambios para deshacer.", parent=self)
                return
            last_snap = self._history.pop()
        try:
            restored = json.loads(last_snap)
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo restaurar el estado: {e}", parent=self)
            return
        self.data = restored
        usuarios = self.data.setdefault("usuarios", [])
        for idx, u in enumerate(usuarios, start=1):
            u.setdefault("consecutivo", idx)
            u.setdefault("servicios", {}).setdefault("medicamentos",
                u.get("servicios", {}).get("medicamentos", []))
        self.refresh_users_table()
        self.schedule_autosave()
        self.status_var.set("Se ha regresado al estado anterior (undo).")

    # -----------------------
    # Filtrado
    # -----------------------
    def _on_filter_key(self, event=None):
        if self._filter_debounce:
            try:
                self.after_cancel(self._filter_debounce)
            except Exception:
                pass
        self._filter_debounce = self.after(300, lambda: self.refresh_users_table())

    # -----------------------
    # Duplicados
    # -----------------------
    def get_duplicates_set(self) -> set:
        usuarios = self.data.get("usuarios", [])
        seen: Dict[str, int] = {}
        for u in usuarios:
            doc = str(u.get("numDocumentoIdentificacion") or "").strip()
            if doc:
                seen[doc] = seen.get(doc, 0) + 1
        return {d for d, cnt in seen.items() if cnt > 1}

    def highlight_duplicate_users(self):
        seen: Dict[str, List[str]] = {}
        for it in self.users_tree.get_children():
            vals = self.users_tree.item(it, "values")
            doc = vals[1] if len(vals) > 1 else ""
            seen.setdefault(doc, []).append(it)
        dup_docs = {d for d, rows in seen.items() if len(rows) > 1 and d.strip() != ""}
        for doc, rows in seen.items():
            tag = "dup" if doc in dup_docs else ""
            for r in rows:
                existing = list(self.users_tree.item(r, "tags"))
                if "dup" in existing:
                    existing.remove("dup")
                if tag:
                    existing.append("dup")
                self.users_tree.item(r, tags=tuple(existing))

    # -----------------------
    # Abrir JSON
    # -----------------------
    def on_open_json(self):
        path = filedialog.askopenfilename(
            title="Abrir JSON de usuarios",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        if not path:
            return
        self.status_var.set("Cargando archivo...")
        def _load():
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.after(0, lambda: self._on_json_loaded(path, data, None))
            except Exception as e:
                self.after(0, lambda: self._on_json_loaded(path, None, str(e)))
        EXEC.submit(_load)

    def _on_json_loaded(self, path: str, data: Optional[Dict[str, Any]], err: Optional[str]):
        if err:
            messagebox.showerror("Error", f"No se pudo abrir JSON: {err}", parent=self)
            self.status_var.set("Error cargando archivo")
            return
        self.data = data or {}
        self.json_path = path
        usuarios = self.data.setdefault("usuarios", [])
        for idx, u in enumerate(usuarios, start=1):
            u.setdefault("consecutivo", idx)
            u.setdefault("servicios", {}).setdefault("medicamentos",
                u.get("servicios", {}).get("medicamentos", []))
        with self._history_lock:
            self._history.clear()
        try:
            with self._history_lock:
                self._history.append(compact_json_dump(self.data))
        except Exception:
            pass
        self._apply_initial_corrections()
        self.refresh_users_table()
        self.status_var.set(f"Cargado: {os.path.basename(path)}")

    # -----------------------
    # Autosave / Guardar
    # -----------------------
    def schedule_autosave(self):
        if self._autosave_after_id:
            try:
                self.after_cancel(self._autosave_after_id)
            except Exception:
                pass
        self._autosave_after_id = self.after(1500, self._do_autosave)

    def _do_autosave(self):
        self._autosave_after_id = None
        if not self.json_path:
            return
        try:
            snapshot = json.loads(compact_json_dump(self.data))
        except Exception:
            snapshot = self.data
        path = self.json_path
        self.status_var.set("Guardando automáticamente...")
        def _write():
            try:
                with self._save_lock:
                    with open(path, "w", encoding="utf-8") as f:
                        f.write(compact_json_dump(snapshot))
                self.after(0, lambda: self.status_var.set(
                    f"Guardado automático: {os.path.basename(path)}"))
            except Exception as e:
                self.after(0, lambda: self.status_var.set(f"Error guardando: {e}"))
        EXEC.submit(_write)

    def on_save_now(self):
        if not self.json_path:
            messagebox.showwarning("Sin archivo", "Primero abre un archivo JSON.", parent=self)
            return
        try:
            snapshot = json.loads(compact_json_dump(self.data))
        except Exception:
            snapshot = self.data
        path = self.json_path
        self.status_var.set("Guardando...")
        def _write_now():
            try:
                with self._save_lock:
                    with open(path, "w", encoding="utf-8") as f:
                        f.write(compact_json_dump(snapshot))
                self.after(0, lambda: messagebox.showinfo("Guardado", f"Guardado en {path}", parent=self))
                self.after(0, lambda: self.status_var.set(f"Guardado: {os.path.basename(path)}"))
            except Exception as e:
                self.after(0, lambda: messagebox.showerror("Error", f"No se pudo guardar: {e}", parent=self))
        EXEC.submit(_write_now)

    # -----------------------
    # Tabla usuarios
    # -----------------------
    def refresh_users_table(self, filter_doc: Optional[str] = None):
        usuarios: List[Dict[str, Any]] = self.data.get("usuarios", [])
        ft = filter_doc if filter_doc is not None else self._filter_var.get().strip()

        if ft:
            usuarios_display = [u for u in usuarios
                                if ft in str(u.get("numDocumentoIdentificacion", ""))]
        else:
            usuarios_display = usuarios

        # ── Autofiltro duplicados ────────────────────────────────────────
        dup_set = self.get_duplicates_set()
        if dup_set:
            usuarios_display = [u for u in usuarios_display
                                if str(u.get("numDocumentoIdentificacion") or "") in dup_set]

        # ── Autofiltro CUMs malos ────────────────────────────────────────
        bad_cum_set = self.get_bad_cum_set()
        if bad_cum_set:
            if self._filter_bad_cum:
                # Activo: rojo oscuro con X
                self._bad_cum_btn.configure(fg_color="#c62828", hover_color="#b71c1c",
                                            text=f"⚠ CUMs malos ({len(bad_cum_set)})  ✕")
            else:
                # Hay malos pero filtro desactivado: naranja con contador
                self._bad_cum_btn.configure(fg_color="#e65100", hover_color="#bf360c",
                                            text=f"⚠ Ver CUMs malos ({len(bad_cum_set)})")
        else:
            # Sin malos: desactivar filtro y apagar botón
            self._filter_bad_cum = False
            self._bad_cum_btn.configure(fg_color="gray40", hover_color="gray30",
                                        text="⚠ Ver CUMs malos")

        if self._filter_bad_cum and bad_cum_set:
            usuarios_display = [u for u in usuarios_display
                                if str(u.get("numDocumentoIdentificacion") or "") in bad_cum_set]

        self.users_tree.delete(*self.users_tree.get_children())
        for u in usuarios_display:
            n_vacunas  = len(u.get("servicios", {}).get("medicamentos", []))
            cum_status = self._cum_status_for_user(u)
            vals = (
                str(u.get("consecutivo", "")),
                str(u.get("numDocumentoIdentificacion", "")),
                str(u.get("fechaNacimiento", "")),
                str(u.get("codSexo", "")),
                str(u.get("tipoDocumentoIdentificacion", "")),
                str(u.get("tipoUsuario", "")),
                str(n_vacunas),
                cum_status,
            )
            # Color solo para CUMs malos; los buenos no llevan tag de color
            tag = ""
            if VACCINE_DICT.loaded():
                doc = str(u.get("numDocumentoIdentificacion") or "")
                if doc in bad_cum_set:
                    # distinguir: ✗ = no encontrado, ≈ = formato incorrecto
                    tag = "cum_missing" if "✗" in cum_status else "cum_warn"
            self.users_tree.insert("", "end", values=vals, tags=(tag,))

        self.highlight_duplicate_users()
        self._update_header_stats()

    def _on_user_double_click(self, event):
        item = self.users_tree.identify_row(event.y)
        col  = self.users_tree.identify_column(event.x)
        if not item or not col:
            return
        col_idx = int(col.replace("#", "")) - 1
        editable_map = {1: "numDocumentoIdentificacion", 2: "fechaNacimiento", 3: "codSexo"}
        if col_idx not in editable_map:
            return
        current = self.users_tree.item(item, "values")[col_idx]
        new = simpledialog.askstring("Editar", "Nuevo valor:", initialvalue=current, parent=self)
        if new is None:
            return
        visible = self._get_visible_users()
        row_idx = list(self.users_tree.get_children()).index(item)
        if row_idx < 0 or row_idx >= len(visible):
            return
        self.push_history("edit_user")
        user = visible[row_idx]
        key = editable_map[col_idx]
        if key == "fechaNacimiento":
            parsed = parse_date_input(new)
            user[key] = parsed if parsed else new
        else:
            user[key] = new
        age = calc_age_from_ymd(user.get("fechaNacimiento")) if user.get("fechaNacimiento") else None
        if age is not None:
            user["tipoUsuario"] = determine_tipo_usuario_by_age(age)
            user["tipoDocumentoIdentificacion"] = determine_tipo_documento_by_age(age)
        self.refresh_users_table()
        self.schedule_autosave()

    # -----------------------
    # Helper: lista visible actual (respeta todos los filtros activos)
    # -----------------------
    def _get_visible_users(self) -> List[Dict[str, Any]]:
        usuarios = self.data.get("usuarios", [])
        ft = self._filter_var.get().strip()
        visible = [u for u in usuarios if ft in str(u.get("numDocumentoIdentificacion", ""))] if ft else list(usuarios)
        dup_set = self.get_duplicates_set()
        if dup_set:
            visible = [u for u in visible if str(u.get("numDocumentoIdentificacion") or "") in dup_set]
        if self._filter_bad_cum:
            bcs = self.get_bad_cum_set()
            if bcs:
                visible = [u for u in visible if str(u.get("numDocumentoIdentificacion") or "") in bcs]
        return visible

    # -----------------------
    # Panel medicamentos
    # -----------------------
    def on_open_meds_panel(self):
        sel = self.users_tree.selection()
        if not sel:
            messagebox.showinfo("Medicamentos", "Seleccione un usuario primero.", parent=self)
            return
        row = self.users_tree.index(sel[0])
        visible = self._get_visible_users()
        if row >= len(visible):
            return
        user = visible[row]
        key = user.get("numDocumentoIdentificacion") or str(user.get("consecutivo", row))
        if key in self.open_meds_windows:
            self.open_meds_windows[key].lift()
            return
        w = MedsWindow(self, user)
        self.open_meds_windows[key] = w
        def on_close_cleanup(k=key):
            self.open_meds_windows.pop(k, None)
        w.bind("<Destroy>", lambda e: on_close_cleanup())

    # -----------------------
    # Añadir / Eliminar usuario
    # -----------------------
    def add_user(self):
        dlg = Toplevel(self)
        dlg.title("Nuevo paciente")
        dlg.resizable(False, False)
        dlg.grab_set()

        fields_def = [
            ("Nº Documento *",    "numDocumentoIdentificacion", ""),
            ("Fecha Nacimiento *", "fechaNacimiento",            "DD/MM/AAAA o DD MM AAAA"),
            ("Sexo (M/F)",         "codSexo",                    ""),
        ]

        entries: Dict[str, ctk.CTkEntry] = {}
        frm = ctk.CTkFrame(dlg)
        frm.pack(padx=20, pady=16, fill="both", expand=True)

        for i, (label, key, placeholder) in enumerate(fields_def):
            ctk.CTkLabel(frm, text=label, anchor="w", font=ctk.CTkFont(size=12)).grid(
                row=i, column=0, sticky="w", padx=(0, 12), pady=6)
            e = ctk.CTkEntry(frm, placeholder_text=placeholder, width=220,
                             font=ctk.CTkFont(size=12))
            e.grid(row=i, column=1, sticky="ew", pady=6)
            entries[key] = e

        frm.grid_columnconfigure(1, weight=1)
        result: Dict[str, Any] = {}

        def _on_accept():
            numdoc = entries["numDocumentoIdentificacion"].get().strip()
            if not numdoc:
                messagebox.showwarning("Campo requerido", "El Nº de documento es obligatorio.", parent=dlg)
                return
            dob_raw = entries["fechaNacimiento"].get().strip()
            dob = parse_date_input(dob_raw) if dob_raw else ""
            if not dob:
                messagebox.showwarning("Fecha inválida", "Ingrese una fecha válida.", parent=dlg)
                return
            sexo = entries["codSexo"].get().strip().upper()
            if not sexo:
                messagebox.showwarning("Campo requerido", "El sexo es obligatorio.", parent=dlg)
                return
            age = calc_age_from_ymd(dob) if dob else None
            tipo_doc = determine_tipo_documento_by_age(age) if age is not None else "CC"
            tipo_usu = determine_tipo_usuario_by_age(age)   if age is not None else "07"
            result["user"] = {
                "consecutivo":                  0,
                "tipoDocumentoIdentificacion":  tipo_doc,
                "numDocumentoIdentificacion":   numdoc,
                "tipoUsuario":                  tipo_usu,
                "fechaNacimiento":              dob,
                "codSexo":                      sexo,
                "codPaisResidencia":            AUTO_CONSTANTS["codPaisResidencia"],
                "codMunicipioResidencia":       AUTO_CONSTANTS["codMunicipioResidencia"],
                "codZonaTerritorialResidencia": AUTO_CONSTANTS["codZonaTerritorialResidencia"],
                "incapacidad":                 AUTO_CONSTANTS["incapacidad"],
                "codPaisOrigen":               AUTO_CONSTANTS["codPaisOrigen"],
                "servicios":                   {"medicamentos": [default_med_entry()]},
            }
            dlg.destroy()

        def _on_cancel():
            dlg.destroy()

        btn_row = ctk.CTkFrame(dlg, fg_color="transparent")
        btn_row.pack(padx=20, pady=(0, 16), fill="x")
        ctk.CTkButton(btn_row, text="Registrar", width=110, command=_on_accept).pack(side="left", padx=(0, 8))
        ctk.CTkButton(btn_row, text="Cancelar",  width=90,  command=_on_cancel).pack(side="left")
        dlg.bind("<Return>", lambda e: _on_accept())
        dlg.bind("<Escape>", lambda e: _on_cancel())

        self.update_idletasks()
        dlg.update_idletasks()
        x = self.winfo_x() + (self.winfo_width()  - dlg.winfo_width())  // 2
        y = self.winfo_y() + (self.winfo_height() - dlg.winfo_height()) // 2
        dlg.geometry(f"+{x}+{y}")
        self.wait_window(dlg)

        if not result:
            return

        self.push_history("add_user")
        usuarios = self.data.setdefault("usuarios", [])
        max_cons = max((u.get("consecutivo", 0) for u in usuarios), default=0)
        new_user = result["user"]
        new_user["consecutivo"] = max_cons + 1
        usuarios.append(new_user)
        self.refresh_users_table()
        self.schedule_autosave()

        vac_result: Dict[str, Any] = {}
        _show_vaccine_form(
            self, vac_result,
            title=f"Biológico para {new_user['numDocumentoIdentificacion']}",
            use_zero=self.use_zero_var.get()
        )
        if vac_result:
            med = new_user["servicios"]["medicamentos"][0]
            med.update(vac_result["med"])
            self.schedule_autosave()

        key = new_user.get("numDocumentoIdentificacion") or str(new_user["consecutivo"])
        w = MedsWindow(self, new_user)
        self.open_meds_windows[key] = w
        def _cleanup(k=key):
            self.open_meds_windows.pop(k, None)
        w.bind("<Destroy>", lambda e: _cleanup())

    def remove_user(self):
        sel = self.users_tree.selection()
        if not sel:
            messagebox.showinfo("Eliminar usuario", "Seleccione un usuario primero.", parent=self)
            return
        row = self.users_tree.index(sel[0])
        usuarios = self.data.get("usuarios", [])
        visible = self._get_visible_users()
        if row >= len(visible):
            return
        user = visible[row]
        if not messagebox.askyesno("Eliminar usuario",
                f"Eliminar usuario {user.get('numDocumentoIdentificacion')}?", parent=self):
            return
        self.push_history("remove_user")
        usuarios.remove(user)
        for idx, u in enumerate(usuarios, start=1):
            u["consecutivo"] = idx
        self.refresh_users_table()
        self.schedule_autosave()

    # -----------------------
    # Auditoría en memoria
    # -----------------------
    def _make_change_code(self, user_id: str, field: str) -> str:
        self._change_counter += 1
        return f"CHG-{user_id}-{field}-{self._change_counter:04d}"

    def _record_audit(self, user_id: str, code: str, field: str,
                      old_val: Any, new_val: Any):
        entry = {"code": code, "field": field, "old": old_val, "new": new_val}
        self._in_memory_audit.setdefault(str(user_id), []).append(entry)

    def _apply_initial_corrections(self):
        usuarios = self.data.get("usuarios", [])
        for expected_idx, u in enumerate(usuarios, start=1):
            user_id = str(u.get("numDocumentoIdentificacion") or u.get("consecutivo") or expected_idx)
            if u.get("consecutivo") != expected_idx:
                old = u.get("consecutivo")
                u["consecutivo"] = expected_idx
                code = self._make_change_code(user_id, "consecutivo")
                self._record_audit(user_id, code, "consecutivo", old, expected_idx)
            original_dob = u.get("fechaNacimiento")
            parsed = parse_date_input(original_dob) if original_dob else None
            if parsed and parsed != original_dob:
                u["fechaNacimiento"] = parsed
                code = self._make_change_code(user_id, "fechaNacimiento")
                self._record_audit(user_id, code, "fechaNacimiento", original_dob, parsed)
            age = calc_age_from_ymd(u.get("fechaNacimiento")) if u.get("fechaNacimiento") else None
            exp_tipo_usuario = determine_tipo_usuario_by_age(age) if age is not None else None
            exp_tipo_doc     = determine_tipo_documento_by_age(age) if age is not None else None
            if exp_tipo_usuario and u.get("tipoUsuario") != exp_tipo_usuario:
                old = u.get("tipoUsuario")
                u["tipoUsuario"] = exp_tipo_usuario
                code = self._make_change_code(user_id, "tipoUsuario")
                self._record_audit(user_id, code, "tipoUsuario", old, exp_tipo_usuario)
            if exp_tipo_doc and u.get("tipoDocumentoIdentificacion") != exp_tipo_doc:
                old = u.get("tipoDocumentoIdentificacion")
                u["tipoDocumentoIdentificacion"] = exp_tipo_doc
                code = self._make_change_code(user_id, "tipoDocumentoIdentificacion")
                self._record_audit(user_id, code, "tipoDocumentoIdentificacion", old, exp_tipo_doc)

    # -----------------------
    # Validar / Autofix
    # -----------------------
    def on_autofix(self):
        if not self.data:
            messagebox.showinfo("Auto-Fix", "Abra un archivo primero.", parent=self)
            return
        self.push_history("on_autofix")
        for u in self.data.get("usuarios", []):
            autofix_user(u)
        self.refresh_users_table()
        self.schedule_autosave()
        self.status_var.set("Auto-Fix aplicado a todos los pacientes.")

    def on_validate(self):
        if not self.data:
            messagebox.showinfo("Validar", "Abra un archivo primero.", parent=self)
            return
        use_zero = self.use_zero_var.get()
        users = sorted(self.data.get("usuarios", []),
                       key=lambda u: u.get("consecutivo", float("inf")))
        messages: List[str] = []
        dup_set = self.get_duplicates_set()
        if dup_set:
            messages.append("⚠ Duplicados detectados: " + ", ".join(sorted(dup_set)))

        if VACCINE_DICT.loaded():
            std = "con cero" if use_zero else "sin cero"
            messages.append(f"[Diccionario cargado · estándar CUM: {std}]")

        for u in users:
            cons = u.get("consecutivo", "(sin consecutivo)")
            doc  = u.get("numDocumentoIdentificacion", "")
            errs = validate_user(u, use_zero=use_zero)
            if errs:
                messages.append(f"Paciente {cons} (doc: {doc}): " + "; ".join(errs))

        if not messages or (len(messages) == 1 and messages[0].startswith("[")):
            messagebox.showinfo("Validación", "Sin errores detectados.", parent=self)
            return

        dlg = Toplevel(self)
        dlg.title("Validación - Errores / Advertencias")
        dlg.geometry("820x500")
        frm = ttk.Frame(dlg)
        frm.pack(fill="both", expand=True, padx=8, pady=8)
        t = tk.Text(frm, wrap="word", font=("Courier", 10))
        t.insert("1.0", "\n".join(messages))
        t.config(state="disabled")
        t.pack(fill="both", expand=True)
        ctk.CTkButton(dlg, text="Cerrar", width=90, command=dlg.destroy).pack(pady=8)
        self.highlight_duplicate_users()


# -----------------------
# MAIN
# -----------------------
def main():
    app = JsonEditor()
    app.mainloop()


if __name__ == "__main__":
    main()