"""Formulario para registrar/editar vacunas."""
import tkinter as tk
from tkinter import messagebox, StringVar
import customtkinter as ctk
from datetime import datetime
from typing import Dict, Any, Optional

from core.vaccine_dict import VaccineDict, cum_canonical, cum_with_zero
from ui.dialogs.vaccine_selector import show_vaccine_selector


def show_vaccine_form(parent_widget, result: Dict[str, Any],
                      vaccine_dict: VaccineDict,
                      title: str = "Registrar biológico",
                      prefill: Optional[Dict[str, Any]] = None,
                      use_zero: bool = False):
    """
    Diálogo con 4 campos obligatorios + botón para seleccionar del diccionario.
    """
    pf = prefill or {}
    dlg = ctk.CTkToplevel(parent_widget)
    dlg.title(title)
    dlg.resizable(False, False)
    dlg.grab_set()
    dlg.transient(parent_widget)

    # Fecha por defecto si no hay prefill
    default_date = pf.get("fechaDispensAdmon") or datetime.now().strftime("%Y-%m-%d %H:%M")

    fields_def = [
        ("Código CUM *", "codTecnologiaSalud", str(pf.get("codTecnologiaSalud") or "")),
        ("Fecha dispensación *", "fechaDispensAdmon", default_date),
        ("Valor unitario (VR Unit) *", "vrUnitMedicamento", str(pf.get("vrUnitMedicamento") or "0")),
        ("Valor servicio (VR Serv.) *", "vrServicio", str(pf.get("vrServicio") or "0")),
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

    # Variable para el nombre de la vacuna
    nom_var = StringVar(value=str(pf.get("nomTecnologiaSalud") or ""))
    nom_lbl = ctk.CTkLabel(frm, textvariable=nom_var, anchor="w",
                           font=ctk.CTkFont(size=11), text_color="gray60")
    nom_lbl.grid(row=1, column=0, columnspan=2, sticky="w", padx=(0, 0), pady=(0, 4))

    def _update_fields_from_vaccine(entry):
        """Actualiza todos los campos con los datos de la vacuna seleccionada."""
        # Actualizar CUM
        raw_cum = str(entry.get("cum", ""))
        display_cum = cum_with_zero(raw_cum) if use_zero else cum_canonical(raw_cum)
        e_cum.delete(0, "end")
        e_cum.insert(0, display_cum or raw_cum)
        
        # Actualizar nombre
        nom_var.set(str(entry.get("nombre", "")))
        
        # SIEMPRE actualizar precios (sin preguntar)
        precio = entry.get("precio")
        if precio is not None:
            # VR Unit
            entries["vrUnitMedicamento"].delete(0, "end")
            entries["vrUnitMedicamento"].insert(0, str(precio))
            
            # VR Servicio
            entries["vrServicio"].delete(0, "end")
            entries["vrServicio"].insert(0, str(precio))
        
        # Opcional: Actualizar también otros campos si existen en el diccionario
        # Por ejemplo, concentración, forma farmacéutica, etc.

    def _on_select_from_dict():
        """Manejador para seleccionar vacuna del diccionario."""
        if not vaccine_dict or not vaccine_dict.loaded():
            messagebox.showwarning(
                "Diccionario no disponible",
                "El diccionario de vacunas no está cargado.\n"
                "Asegúrese de que vaccines.json existe en la raíz del proyecto.",
                parent=dlg
            )
            return
        
        entry = show_vaccine_selector(dlg, vaccine_dict, use_zero)
        if not entry:
            return
        
        # Actualizar todos los campos con la nueva selección
        _update_fields_from_vaccine(entry)
        
        # Dar foco al siguiente campo
        entries["fechaDispensAdmon"].focus()

    btn_dict = ctk.CTkButton(cum_frame, text="📋 Dict.", width=80,
                             font=ctk.CTkFont(size=11),
                             state="normal" if vaccine_dict and vaccine_dict.loaded() else "disabled",
                             command=_on_select_from_dict)
    btn_dict.grid(row=0, column=1, sticky="w")

    # Resto de campos (fila 2 en adelante)
    for i, (label, key, default) in enumerate(fields_def[1:], start=2):
        ctk.CTkLabel(frm, text=label, anchor="w",
                     font=ctk.CTkFont(size=12)).grid(
            row=i, column=0, sticky="w", padx=(0, 14), pady=7)
        e = ctk.CTkEntry(frm, width=260, font=ctk.CTkFont(size=12))
        e.insert(0, default)
        e.grid(row=i, column=1, sticky="ew", pady=7)
        entries[key] = e

    def _on_accept():
        """Guardar la vacuna."""
        cod = entries["codTecnologiaSalud"].get().strip()
        from services.cum_normalizer import clean_cum_value, normalize_cum_by_standard
        cod_limpio = clean_cum_value(cod)
        cod_normalizado = normalize_cum_by_standard(cod_limpio, use_zero)
        
        if cod != cod_normalizado:
            if messagebox.askyesno(
                    "Normalizar CUM",
                    f"El CUM '{cod}' se normalizará a '{cod_normalizado}' según el estándar "
                    f"{'con cero' if use_zero else 'sin cero'}.\n"
                    "¿Aplicar esta corrección?",
                    parent=dlg):
                cod = cod_normalizado
        
        fecha = entries["fechaDispensAdmon"].get().strip()
        vru = entries["vrUnitMedicamento"].get().strip()
        vrs = entries["vrServicio"].get().strip()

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

        if vaccine_dict and vaccine_dict.loaded():
            entry = vaccine_dict.find_by_cum(cod)
            if entry is None:
                if not messagebox.askyesno(
                        "CUM no encontrado",
                        f"El CUM '{cod}' no está en el diccionario de vacunas.\n"
                        "¿Desea continuar de todas formas?",
                        parent=dlg):
                    return

        result["med"] = {
            "codTecnologiaSalud": cod,
            "fechaDispensAdmon": fecha,
            "vrUnitMedicamento": vru_int,
            "vrServicio": vrs_int,
        }
        dlg.destroy()

    def _on_cancel():
        """Cancelar y cerrar."""
        dlg.destroy()

    # Botones
    btn_row = ctk.CTkFrame(dlg, fg_color="transparent")
    btn_row.pack(padx=20, pady=(0, 16), fill="x")
    ctk.CTkButton(btn_row, text="Guardar vacuna", width=130,
                  command=_on_accept).pack(side="left", padx=(0, 8))
    ctk.CTkButton(btn_row, text="Cancelar", width=90,
                  command=_on_cancel).pack(side="left")

    # Bindings
    dlg.bind("<Return>", lambda e: _on_accept())
    dlg.bind("<Escape>", lambda e: _on_cancel())

    # Centrar ventana
    parent_widget.update_idletasks()
    dlg.update_idletasks()
    x = parent_widget.winfo_x() + (parent_widget.winfo_width() - dlg.winfo_width()) // 2
    y = parent_widget.winfo_y() + (parent_widget.winfo_height() - dlg.winfo_height()) // 2
    dlg.geometry(f"+{x}+{y}")
    
    parent_widget.wait_window(dlg)