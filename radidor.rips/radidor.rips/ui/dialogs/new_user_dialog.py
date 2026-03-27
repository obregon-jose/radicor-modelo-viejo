"""Diálogo para crear nuevo usuario."""
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk
from typing import Dict, Any, Optional

from core.utils import parse_date_input
from models.user import create_user_from_form


def show_new_user_dialog(parent_widget) -> Optional[Dict[str, Any]]:
    """
    Muestra diálogo para crear nuevo usuario.
    Devuelve el usuario creado o None si se cancela.
    """
    dlg = ctk.CTkToplevel(parent_widget)
    dlg.title("Nuevo paciente")
    dlg.resizable(False, False)
    dlg.grab_set()

    fields_def = [
        ("Nº Documento *", "numDocumentoIdentificacion", ""),
        ("Fecha Nacimiento *", "fechaNacimiento", "DD/MM/AAAA o DD MM AAAA"),
        ("Sexo (M/F)", "codSexo", ""),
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

        result["user"] = create_user_from_form(numdoc, dob, sexo, 0)  # consecutivo se asignará después
        dlg.destroy()

    def _on_cancel():
        dlg.destroy()

    btn_row = ctk.CTkFrame(dlg, fg_color="transparent")
    btn_row.pack(padx=20, pady=(0, 16), fill="x")
    ctk.CTkButton(btn_row, text="Registrar", width=110, command=_on_accept).pack(side="left", padx=(0, 8))
    ctk.CTkButton(btn_row, text="Cancelar", width=90, command=_on_cancel).pack(side="left")
    dlg.bind("<Return>", lambda e: _on_accept())
    dlg.bind("<Escape>", lambda e: _on_cancel())

    parent_widget.update_idletasks()
    dlg.update_idletasks()
    x = parent_widget.winfo_x() + (parent_widget.winfo_width() - dlg.winfo_width()) // 2
    y = parent_widget.winfo_y() + (parent_widget.winfo_height() - dlg.winfo_height()) // 2
    dlg.geometry(f"+{x}+{y}")
    parent_widget.wait_window(dlg)

    return result.get("user")