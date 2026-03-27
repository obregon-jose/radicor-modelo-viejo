"""Selector de vacunas desde el diccionario."""
import tkinter as tk
from tkinter import ttk, StringVar
import customtkinter as ctk
from typing import Optional, Dict, Any

from core.vaccine_dict import VaccineDict, cum_canonical, cum_with_zero


def show_vaccine_selector(parent_widget, vaccine_dict: VaccineDict, use_zero: bool) -> Optional[Dict[str, Any]]:
    """
    Muestra un buscador de vacunas del diccionario cargado.
    Devuelve la entrada seleccionada o None si se cancela.
    """
    if not vaccine_dict or not vaccine_dict.loaded():
        tk.messagebox.showwarning(
            "Diccionario no cargado",
            "El diccionario de vacunas no está disponible.\n"
            "Asegúrese de que el archivo vaccines.json existe en la raíz del proyecto.",
            parent=parent_widget
        )
        return None

    result: Dict[str, Any] = {}
    dlg = ctk.CTkToplevel(parent_widget)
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
        for e in vaccine_dict.search(query):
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
            tk.messagebox.showinfo("Seleccionar", "Seleccione una vacuna.", parent=dlg)
            return
        row_vals = tree.item(sel[0], "values")
        entry = vaccine_dict.find_by_cum(row_vals[0])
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
    x = parent_widget.winfo_x() + (parent_widget.winfo_width() - dlg.winfo_width()) // 2
    y = parent_widget.winfo_y() + (parent_widget.winfo_height() - dlg.winfo_height()) // 2
    dlg.geometry(f"+{x}+{y}")

    parent_widget.wait_window(dlg)
    return result.get("entry")