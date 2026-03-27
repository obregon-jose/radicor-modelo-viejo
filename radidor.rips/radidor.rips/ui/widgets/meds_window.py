"""Ventana de gestión de medicamentos para un usuario."""
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import customtkinter as ctk
from datetime import datetime
from typing import Dict, Any, Optional

from core.vaccine_dict import VaccineDict
from core.validators import default_med_entry
from ui.dialogs.vaccine_form import show_vaccine_form


class MedsWindow(ctk.CTkToplevel):
    """Ventana para gestionar medicamentos de un usuario."""

    def __init__(self, parent_editor: "JsonEditor", user: Dict[str, Any]):  # type: ignore
        super().__init__(parent_editor)
        self.parent_editor = parent_editor
        self.user = user
        self.vaccine_dict = parent_editor.vaccine_dict
        self.use_zero = parent_editor.use_zero_var.get()
        self.title(f"Medicamentos - Usuario {self.user.get('numDocumentoIdentificacion', '')}")
        parent_w = parent_editor.winfo_width() or 900
        parent_h = parent_editor.winfo_height() or 480
        self.geometry(f"{int(parent_w * 0.9)}x{int(parent_h * 0.9)}")
        self.minsize(640, 360)
        
        # Hacer modal
        self.transient(parent_editor)
        self.grab_set()
        self.focus_force()
        
        self._autosave_timer: Optional[int] = None
        self._setup_ui()
        self.load_meds()
        
        # Centrar respecto al padre
        self.update_idletasks()
        x = parent_editor.winfo_x() + (parent_editor.winfo_width() - self.winfo_width()) // 2
        y = parent_editor.winfo_y() + (parent_editor.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{x}+{y}")

    def _setup_ui(self):
        frm = ctk.CTkFrame(self)
        frm.pack(fill="both", expand=True, padx=8, pady=8)
        top = ctk.CTkFrame(frm)
        top.pack(fill="x", pady=(0, 6))
        ctk.CTkButton(top, text="Añadir", width=90, command=self.add_med).pack(side="left", padx=4)
        ctk.CTkButton(top, text="Eliminar", width=90, command=self.remove_med).pack(side="left", padx=4)

        cols = ("consecutivo", "codTecnologiaSalud", "nomTecnologiaSalud", "fechaDispensAdmon",
                "cantidadMedicamento", "vrUnitMedicamento", "vrServicio")
        self.tree = ttk.Treeview(frm, columns=cols, show="headings", selectmode="browse")
        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=120, anchor="w", stretch=True)
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<Double-1>", self._on_double_click)
        self.status_var = tk.StringVar(value="Medicamentos")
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
        """Carga los medicamentos del usuario en la tabla."""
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
        self.status_var.set(f"Medicamentos: {len(meds)}")

    def add_med(self):
        """Añade un nuevo medicamento."""
        result: Dict[str, Any] = {}
        show_vaccine_form(self, result, self.vaccine_dict,
                         use_zero=self.use_zero)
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
        """Elimina el medicamento seleccionado."""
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
        """Maneja doble click en la tabla."""
        item = self.tree.identify_row(event.y)
        col = self.tree.identify_column(event.x)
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
        """Programa autoguardado."""
        self.status_var.set("Guardado automático pendiente...")
        self.parent_editor.schedule_autosave()
        if self._autosave_timer:
            try:
                self.after_cancel(self._autosave_timer)
            except Exception:
                pass
        self._autosave_timer = self.after(1200, self._do_autosave)

    def _do_autosave(self):
        """Ejecuta autoguardado."""
        self.status_var.set("Guardado automático (medicamentos)")
        self._autosave_timer = None