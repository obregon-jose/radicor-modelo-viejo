"""Ventana principal del editor JSON."""
import os
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, StringVar, BooleanVar
import customtkinter as ctk
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, Any, Optional, List, Tuple

from config.constants import (
    AUTO_CONSTANTS,
    AUTOSAVE_DELAY,
    FILTER_DEBOUNCE
)
from config.settings import (
    DEFAULT_WINDOW_WIDTH,
    DEFAULT_WINDOW_HEIGHT,
    MIN_WINDOW_WIDTH,
    MIN_WINDOW_HEIGHT,
    TAG_COLORS,
    BAD_CUM_BUTTON
)

from core.vaccine_dict import VaccineDict
from core.validators import (
    set_vaccine_dict, validate_user, autofix_user,
    determine_tipo_documento_by_age, determine_tipo_usuario_by_age
)
from core.utils import parse_date_input, calc_age_from_ymd, compact_json_dump, safe_int
from core import validators as validators_module

from services.file_service import FileService
from services.audit_service import AuditService
from services.cum_service import (
    normalize_all_cums, get_bad_cum_set, get_cum_status_for_user
)

from ui.dialogs.vaccine_selector import show_vaccine_selector
from ui.dialogs.vaccine_form import show_vaccine_form
from ui.dialogs.new_user_dialog import show_new_user_dialog
from ui.dialogs.validation_dialog import show_validation_results
from ui.widgets.meds_window import MedsWindow

from models.user import renumber_users

# Executor para operaciones en segundo plano
EXEC = ThreadPoolExecutor(max_workers=4)


class JsonEditor(ctk.CTk):
    """Ventana principal del editor."""

    def __init__(self):
        super().__init__()
        self.title("Editor JSON - Usuarios / Medicamentos")
        self._setup_window_geometry()

        # Servicios
        self.file_service = FileService()
        self.audit_service = AuditService()
        self.vaccine_dict = VaccineDict()

        # Estado
        self.json_path: Optional[str] = None
        self.data: Dict[str, Any] = {}
        self.open_meds_windows: Dict[str, MedsWindow] = {}

        self._autosave_after_id: Optional[int] = None
        self._filter_debounce = None
        self._filter_bad_cum = False

        # Variables de UI
        self._filter_var = StringVar()
        self.use_zero_var = BooleanVar(value=False)

        # Configurar validadores con el diccionario
        set_vaccine_dict(self.vaccine_dict)
        validators_module.VACCINE_DICT = self.vaccine_dict

        self._setup_ui()
        self._setup_bindings()

        # Carga automática de vaccines.json (SIEMPRE al iniciar)
        self.after(100, self._autoload_vaccine_dict)

    def _setup_window_geometry(self):
        """Configura la geometría de la ventana."""
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        try:
            w = int(sw * 0.9)
            h = int(sh * 0.85)
            self.geometry(f"{w}x{h}")
            self.minsize(MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT)
        except Exception:
            self.geometry(f"{DEFAULT_WINDOW_WIDTH}x{DEFAULT_WINDOW_HEIGHT}")
            self.minsize(MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT)

    def _setup_bindings(self):
        """Configura los atajos de teclado."""
        self.bind_all("<Control-o>", lambda e: self.on_open_json())
        self.bind_all("<Control-s>", lambda e: self.on_save_now())
        self.bind_all("<Control-z>", lambda e: self.on_undo())

    # -----------------------
    # UI Setup
    # -----------------------
    def _setup_ui(self):
        """Configura la interfaz de usuario."""
        header = ctk.CTkFrame(self)
        header.pack(fill="x", padx=8, pady=(8, 4))

        self._setup_header_row0(header)
        self._setup_header_row1(header)
        self._setup_header_row2(header)
        self._setup_users_table()
        self._setup_status_bar()

        self.refresh_users_table()

    def _setup_header_row0(self, parent):
        """Fila 0: Estadísticas."""
        row0 = ctk.CTkFrame(parent, fg_color="transparent")
        row0.pack(fill="x", padx=8, pady=(6, 2))

        self.users_label_var = StringVar(value="Pacientes: 0")
        self.vaccines_label_var = StringVar(value="Vacunas: 0")
        self.total_label_var = StringVar(value="Total Facturado: $0")
        self.mismatch_label_var = StringVar(value="Desajustes VR: 0")
        self.dict_label_var = StringVar(value="Diccionario: no cargado")

        lbl_kw = {"font": ctk.CTkFont(size=12), "anchor": "w"}
        ctk.CTkLabel(row0, textvariable=self.users_label_var, **lbl_kw).grid(row=0, column=0, padx=(0, 20), sticky="w")
        ctk.CTkLabel(row0, textvariable=self.vaccines_label_var, **lbl_kw).grid(row=0, column=1, padx=(0, 20), sticky="w")
        ctk.CTkLabel(row0, textvariable=self.total_label_var, **lbl_kw).grid(row=0, column=2, padx=(0, 20), sticky="w")
        ctk.CTkLabel(row0, textvariable=self.mismatch_label_var, **lbl_kw).grid(row=0, column=3, padx=(0, 20), sticky="w")
        ctk.CTkLabel(row0, textvariable=self.dict_label_var,
                     font=ctk.CTkFont(size=12), anchor="w",
                     text_color="gray60").grid(row=0, column=4, padx=(0, 0), sticky="w")

    def _setup_header_row1(self, parent):
        """Fila 1: Archivo · Datos."""
        row1 = ctk.CTkFrame(parent, fg_color="transparent")
        row1.pack(fill="x", padx=8, pady=(2, 1))

        c = 0
        self._hbtn(row1, "Abrir", c, self.on_open_json); c += 1
        self._hbtn(row1, "Guardar", c, self.on_save_now); c += 1
        self._hbtn(row1, "Deshacer", c, self.on_undo); c += 1
        self._vsep(row1, c); c += 1
        self._hbtn(row1, "Validar", c, self.on_validate); c += 1
        self._hbtn(row1, "Auto-Fix", c, self.on_autofix); c += 1

    def _setup_header_row2(self, parent):
        """Fila 2: Pacientes · Normalizar CUMs · Filtro."""
        row2 = ctk.CTkFrame(parent, fg_color="transparent")
        row2.pack(fill="x", padx=8, pady=(1, 6))
        row2.grid_columnconfigure(9, weight=1)

        c = 0
        self._hbtn(row2, "Medicamentos", c, self.on_open_meds_panel); c += 1
        self._hbtn(row2, "Nuevo usuario", c, self.add_user); c += 1
        self._hbtn(row2, "Eliminar", c, self.remove_user); c += 1
        self._vsep(row2, c); c += 1

        # NUEVO: Botón de limpieza rápida de CUMs
        self._hbtn(row2, "🧹 Limpiar CUMs", c, self.on_clean_cum_formats); c += 1
        
        # Mantener Normalizar CUMs
        self._hbtn(row2, "🔧 Normalizar CUMs", c, self.on_normalize_cums); c += 1

        # Botón autofiltro CUMs malos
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

    def _hbtn(self, parent, text: str, col: int, command,
              state: str = "normal") -> ctk.CTkButton:
        """Helper para crear botones en el header."""
        btn = ctk.CTkButton(
            parent, text=text, height=28,
            font=ctk.CTkFont(size=12),
            corner_radius=6, command=command, state=state
        )
        btn.grid(row=0, column=col, padx=3, pady=2, sticky="w")
        return btn

    def _vsep(self, parent, col: int):
        """Helper para crear separadores verticales."""
        ctk.CTkFrame(parent, width=1, height=22, fg_color="gray50").grid(
            row=0, column=col, padx=6, pady=3, sticky="ns"
        )

    def _setup_users_table(self):
        """Configura la tabla de usuarios."""
        users_frame = ctk.CTkFrame(self)
        users_frame.pack(fill="both", expand=True, padx=8, pady=(4, 4))

        col_map = {
            "consecutivo": ("#", 50),
            "numDocumentoIdentificacion": ("Nº Documento", 150),
            "fechaNacimiento": ("Fecha Nac.", 110),
            "codSexo": ("Sexo", 55),
            "tipoDocumentoIdentificacion": ("Tipo Doc.", 90),
            "tipoUsuario": ("Tipo Usuario", 90),
            "vacunas": ("Vacunas", 70),
            "cum_status": ("CUM Status", 110),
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

        # Configurar tags de color
        for tag, colors in TAG_COLORS.items():
            self.users_tree.tag_configure(tag, **colors)

    def _adjust_user_columns(self):
        """Ajusta el ancho de las columnas de la tabla."""
        try:
            total = max(self.users_tree.winfo_width(), 200)
            counts = len(self.users_tree["columns"])
            base = int(total / counts)
            for c in self.users_tree["columns"]:
                self.users_tree.column(c, width=base)
        except Exception:
            pass

    def _setup_status_bar(self):
        """Configura la barra de estado."""
        self.status_var = StringVar(value="Listo  ·  Ctrl+O para abrir un archivo")
        ctk.CTkLabel(
            self, textvariable=self.status_var, anchor="w",
            font=ctk.CTkFont(size=11), text_color="gray60"
        ).pack(fill="x", padx=10, pady=(0, 6))


    def on_clean_cum_formats(self):
        """Limpia rápidamente todos los CUMs (espacios, ceros en parte principal, guiones)."""
        if not self.data:
            messagebox.showinfo("Limpiar CUMs", "Abra un archivo JSON primero.", parent=self)
            return
        
        std_label = "con cero (20018959-03)" if self.use_zero_var.get() else "sin cero (20018959-3)"
        
        if not messagebox.askyesno(
                "Limpiar formatos CUM",
                f"Se eliminarán espacios, ceros a la izquierda (solo en parte principal) y guiones al final.\n\n"
                f"Luego se aplicará el estándar seleccionado: {std_label}\n\n"
                "Ejemplos:\n"
                "  '20018959 - 03-'  → según estándar\n"
                "  '020018959-03'    → según estándar\n"
                "  '20018959 - 03'   → según estándar\n\n"
                "¿Desea continuar?",
                parent=self):
            return
        
        self.push_history("clean_cum_formats")
        from services.cum_normalizer import apply_cum_normalization_to_data
        cambios = apply_cum_normalization_to_data(self.data, self.use_zero_var.get())
        
        self.refresh_users_table()
        self.schedule_autosave()
        self.status_var.set(f"Formatos CUM limpiados ({cambios} cambios).")
        messagebox.showinfo("Completado", f"Se han limpiado {cambios} CUMs.", parent=self)
    # -----------------------
    # Event Handlers
    # -----------------------
    def _on_cum_standard_changed(self, value: str):
        """Cambia el estándar CUM."""
        self.use_zero_var.set("Con cero" in value)
        self.refresh_users_table()

    def _on_filter_key(self, event=None):
        """Maneja la entrada en el filtro."""
        if self._filter_debounce:
            try:
                self.after_cancel(self._filter_debounce)
            except Exception:
                pass
        self._filter_debounce = self.after(FILTER_DEBOUNCE, lambda: self.refresh_users_table())

    def _toggle_bad_cum_filter(self):
        """Activa/desactiva el filtro de CUMs malos."""
        self._filter_bad_cum = not self._filter_bad_cum
        bad_set = self.get_bad_cum_set()
        if self._filter_bad_cum:
            self._bad_cum_btn.configure(
                fg_color=BAD_CUM_BUTTON["active"]["fg"],
                hover_color=BAD_CUM_BUTTON["active"]["hover"],
                text=f"⚠ CUMs malos ({len(bad_set)})  ✕"
            )
        else:
            if bad_set:
                self._bad_cum_btn.configure(
                    fg_color=BAD_CUM_BUTTON["warning"]["fg"],
                    hover_color=BAD_CUM_BUTTON["warning"]["hover"],
                    text=f"⚠ Ver CUMs malos ({len(bad_set)})"
                )
            else:
                self._bad_cum_btn.configure(
                    fg_color=BAD_CUM_BUTTON["inactive"]["fg"],
                    hover_color=BAD_CUM_BUTTON["inactive"]["hover"],
                    text="⚠ Ver CUMs malos"
                )
        self.refresh_users_table()

    def _on_user_double_click(self, event):
        """Maneja doble click en la tabla de usuarios."""
        item = self.users_tree.identify_row(event.y)
        col = self.users_tree.identify_column(event.x)
        if not item or not col:
            return
        col_idx = int(col.replace("#", "")) - 1
        editable_map = {1: "numDocumentoIdentificacion", 2: "fechaNacimiento", 3: "codSexo"}
        if col_idx not in editable_map:
            return
        current = self.users_tree.item(item, "values")[col_idx]
        new = tk.simpledialog.askstring("Editar", "Nuevo valor:", initialvalue=current, parent=self)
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
    # Operaciones con archivos
    # -----------------------
    def on_open_json(self):
        """Abre un archivo JSON."""
        path = filedialog.askopenfilename(
            title="Abrir JSON de usuarios",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        if not path:
            return
        self.status_var.set("Cargando archivo...")

        def _load():
            data, err = self.file_service.load_json(path)
            self.after(0, lambda: self._on_json_loaded(path, data, err))

        EXEC.submit(_load)

    def _on_json_loaded(self, path: str, data: Optional[Dict[str, Any]], err: Optional[str]):
        """Callback cuando se carga el JSON."""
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
        self.audit_service.clear_history()
        self.audit_service.push_history(self.data)
        self._apply_initial_corrections()
        self.refresh_users_table()
        self.status_var.set(f"Cargado: {os.path.basename(path)}")

    def on_save_now(self):
        """Guarda el archivo actual."""
        if not self.json_path:
            messagebox.showwarning("Sin archivo", "Primero abre un archivo JSON.", parent=self)
            return
        self.status_var.set("Guardando...")

        def _write_now():
            success, err = self.file_service.save_json(self.json_path, self.data)
            if success:
                self.after(0, lambda: messagebox.showinfo("Guardado", f"Guardado en {self.json_path}", parent=self))
                self.after(0, lambda: self.status_var.set(f"Guardado: {os.path.basename(self.json_path)}"))
            else:
                self.after(0, lambda: messagebox.showerror("Error", f"No se pudo guardar: {err}", parent=self))

        EXEC.submit(_write_now)

    def schedule_autosave(self):
        """Programa un autoguardado."""
        if self._autosave_after_id:
            try:
                self.after_cancel(self._autosave_after_id)
            except Exception:
                pass
        self._autosave_after_id = self.after(AUTOSAVE_DELAY, self._do_autosave)

    def _do_autosave(self):
        """Ejecuta el autoguardado."""
        self._autosave_after_id = None
        if not self.json_path:
            return
        self.status_var.set("Guardando automáticamente...")

        def _write():
            success, err = self.file_service.save_json(self.json_path, self.data)
            if success:
                self.after(0, lambda: self.status_var.set(
                    f"Guardado automático: {os.path.basename(self.json_path)}"))
            else:
                self.after(0, lambda: self.status_var.set(f"Error guardando: {err}"))

        EXEC.submit(_write)

    # -----------------------
    # Diccionario de vacunas - ELIMINADA CARGA MANUAL
    # -----------------------
    def _autoload_vaccine_dict(self):
        """Carga vaccines.json automáticamente desde la raíz del proyecto."""
        # Obtener la raíz del proyecto (directorio que contiene main.py)
        script_dir = os.path.dirname(os.path.abspath(__file__))  # ui/
        project_root = os.path.dirname(script_dir)  # raíz del proyecto
        auto_path = os.path.join(project_root, "vaccines.json")

        if not os.path.isfile(auto_path):
            self.dict_label_var.set("Diccionario: vaccines.json no encontrado")
            self.status_var.set("⚠ Archivo vaccines.json no encontrado en la raíz del proyecto")
            return

        groups = self.vaccine_dict.groups_in_file(auto_path)
        chosen_group = groups[0] if groups else None
        ok, msg = self.vaccine_dict.load(auto_path, chosen_group)
        if ok:
            self.dict_label_var.set(f"Diccionario: vaccines.json · {msg}")
            self.status_var.set(f"✅ vaccines.json cargado automáticamente: {msg}")
            self.refresh_users_table()
        else:
            self.dict_label_var.set(f"Diccionario: error - {msg}")
            self.status_var.set(f"❌ Error cargando vaccines.json: {msg}")

    # -----------------------
    # Operaciones con usuarios
    # -----------------------
    def add_user(self):
        """Añade un nuevo usuario."""
        from ui.dialogs.new_user_dialog import show_new_user_dialog
        user_data = show_new_user_dialog(self)
        if not user_data:
            return

        self.push_history("add_user")
        usuarios = self.data.setdefault("usuarios", [])
        max_cons = max((u.get("consecutivo", 0) for u in usuarios), default=0)
        user_data["consecutivo"] = max_cons + 1
        usuarios.append(user_data)
        self.refresh_users_table()
        self.schedule_autosave()

        vac_result: Dict[str, Any] = {}
        from ui.dialogs.vaccine_form import show_vaccine_form
        show_vaccine_form(
            self, vac_result, self.vaccine_dict,
            title=f"Biológico para {user_data['numDocumentoIdentificacion']}",
            use_zero=self.use_zero_var.get()
        )
        if vac_result:
            med = user_data["servicios"]["medicamentos"][0]
            med.update(vac_result["med"])
            self.schedule_autosave()

        # Cerrar ventana de medicamentos existente si la hay
        if hasattr(self, '_current_meds_window') and self._current_meds_window is not None:
            try:
                if self._current_meds_window.winfo_exists():
                    self._current_meds_window.destroy()
            except:
                pass
            self._current_meds_window = None
        
        # Abrir medicamentos para el nuevo usuario
        w = MedsWindow(self, user_data)
        self._current_meds_window = w
        
        def on_close():
            self._current_meds_window = None
        
        w.protocol("WM_DELETE_WINDOW", lambda: [on_close(), w.destroy()])

    def remove_user(self):
        """Elimina el usuario seleccionado."""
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
        renumber_users(usuarios)
        self.refresh_users_table()
        self.schedule_autosave()

    def on_open_meds_panel(self):
        """Abre el panel de medicamentos para el usuario seleccionado.
        Si ya hay un panel abierto, lo actualiza con el nuevo usuario y lo trae al frente."""
        sel = self.users_tree.selection()
        if not sel:
            messagebox.showinfo("Medicamentos", "Seleccione un usuario primero.", parent=self)
            return
        
        row = self.users_tree.index(sel[0])
        visible = self._get_visible_users()
        if row >= len(visible):
            return
        
        user = visible[row]
        
        # Si ya hay una ventana de medicamentos abierta
        if hasattr(self, '_current_meds_window') and self._current_meds_window is not None:
            try:
                # Verificar si la ventana aún existe
                if self._current_meds_window.winfo_exists():
                    # Actualizar el usuario y recargar medicamentos
                    self._current_meds_window.user = user
                    self._current_meds_window.title(f"Medicamentos - Usuario {user.get('numDocumentoIdentificacion','')}")
                    self._current_meds_window.load_meds()
                    self._current_meds_window.lift()
                    self._current_meds_window.focus_force()
                    return
            except:
                # La ventana ya no existe, crear una nueva
                pass
        
        # Crear nueva ventana de medicamentos
        w = MedsWindow(self, user)
        self._current_meds_window = w
        
        # Limpiar la referencia cuando se cierre
        def on_close():
            self._current_meds_window = None
        
        w.protocol("WM_DELETE_WINDOW", lambda: [on_close(), w.destroy()])
        

    def on_validate(self):
        """Valida los datos actuales."""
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

        if self.vaccine_dict.loaded():
            std = "con cero" if use_zero else "sin cero"
            messages.append(f"[Diccionario cargado · estándar CUM: {std}]")

        for u in users:
            cons = u.get("consecutivo", "(sin consecutivo)")
            doc = u.get("numDocumentoIdentificacion", "")
            errs = validate_user(u, use_zero=use_zero)
            if errs:
                messages.append(f"Paciente {cons} (doc: {doc}): " + "; ".join(errs))

        if not messages or (len(messages) == 1 and messages[0].startswith("[")):
            messagebox.showinfo("Validación", "Sin errores detectados.", parent=self)
            return

        from ui.dialogs.validation_dialog import show_validation_results
        show_validation_results(self, messages)
        self.highlight_duplicate_users()

    def on_autofix(self):
        """Auto-corrige todos los usuarios."""
        if not self.data:
            messagebox.showinfo("Auto-Fix", "Abra un archivo primero.", parent=self)
            return
        self.push_history("on_autofix")
        use_zero = self.use_zero_var.get()
        for u in self.data.get("usuarios", []):
            autofix_user(u, use_zero)  # Pasar el estándar
        self.refresh_users_table()
        self.schedule_autosave()
        self.status_var.set("Auto-Fix aplicado a todos los pacientes.")

    # -----------------------
    # Operaciones con CUMs
    # -----------------------
    def on_normalize_cums(self):
        """Normaliza todos los CUMs al estándar seleccionado."""
        if not self.data:
            messagebox.showinfo("Normalizar CUMs", "Abra un archivo JSON primero.", parent=self)
            return
        if not self.vaccine_dict.loaded():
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
        revisados, cambiados, log = normalize_all_cums(self.data, use_zero, self.vaccine_dict)

        self._show_normalization_results(std_label, revisados, cambiados, log)
        self.refresh_users_table()
        self.schedule_autosave()
        self.status_var.set(f"CUMs normalizados: {cambiados} de {revisados} revisados.")

    def _show_normalization_results(self, std_label: str, revisados: int, cambiados: int, log: List[str]):
        """Muestra los resultados de la normalización."""
        dlg = ctk.CTkToplevel(self)
        dlg.title("Resultado normalización CUMs")
        dlg.geometry("700x460")
        frm = ttk.Frame(dlg)
        frm.pack(fill="both", expand=True, padx=8, pady=8)

        summary = (
            f"Estándar aplicado: {std_label}\n"
            f"Medicamentos revisados: {revisados}\n"
            f"CUMs normalizados: {cambiados}\n"
            f"Sin cambios: {revisados - cambiados}\n"
            f"{'─' * 60}\n"
        )
        t = tk.Text(frm, wrap="word", font=("Courier", 10))
        t.insert("1.0", summary + "\n".join(log) if log else summary + "(sin cambios)")
        t.config(state="disabled")
        t.pack(fill="both", expand=True)

        btn_close = ctk.CTkButton(dlg, text="Cerrar", width=90, command=dlg.destroy)
        btn_close.pack(pady=8)

    def get_bad_cum_set(self) -> set:
        """Devuelve conjunto de documentos con CUMs problemáticos."""
        return get_bad_cum_set(self.data, self.vaccine_dict, self.use_zero_var.get())

    # -----------------------
    # Historial
    # -----------------------
    def push_history(self, reason: Optional[str] = None):
        """Guarda el estado actual en el historial."""
        self.audit_service.push_history(self.data)

    def on_undo(self, event=None):
        """Deshace el último cambio."""
        restored = self.audit_service.pop_history()
        if restored is None:
            messagebox.showinfo("Regresar", "No hay cambios para deshacer.", parent=self)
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
    # Utilidades de tabla
    # -----------------------
    def refresh_users_table(self, filter_doc: Optional[str] = None):
        """Actualiza la tabla de usuarios."""
        usuarios: List[Dict[str, Any]] = self.data.get("usuarios", [])
        ft = filter_doc if filter_doc is not None else self._filter_var.get().strip()

        if ft:
            usuarios_display = [u for u in usuarios
                                if ft in str(u.get("numDocumentoIdentificacion", ""))]
        else:
            usuarios_display = usuarios

        # Filtro duplicados
        dup_set = self.get_duplicates_set()
        if dup_set:
            usuarios_display = [u for u in usuarios_display
                                if str(u.get("numDocumentoIdentificacion") or "") in dup_set]

        # Filtro CUMs malos
        bad_cum_set = self.get_bad_cum_set()
        self._update_bad_cum_button(bad_cum_set)

        if self._filter_bad_cum and bad_cum_set:
            usuarios_display = [u for u in usuarios_display
                                if str(u.get("numDocumentoIdentificacion") or "") in bad_cum_set]

        self.users_tree.delete(*self.users_tree.get_children())
        for u in usuarios_display:
            n_vacunas = len(u.get("servicios", {}).get("medicamentos", []))
            cum_status = get_cum_status_for_user(u, self.vaccine_dict, self.use_zero_var.get())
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
            tag = ""
            if self.vaccine_dict.loaded():
                doc = str(u.get("numDocumentoIdentificacion") or "")
                if doc in bad_cum_set:
                    tag = "cum_missing" if "✗" in cum_status else "cum_warn"
            self.users_tree.insert("", "end", values=vals, tags=(tag,))

        self.highlight_duplicate_users()
        self._update_header_stats()

    def _update_bad_cum_button(self, bad_cum_set: set):
        """Actualiza el estado del botón de CUMs malos."""
        if bad_cum_set:
            if self._filter_bad_cum:
                self._bad_cum_btn.configure(
                    fg_color=BAD_CUM_BUTTON["active"]["fg"],
                    hover_color=BAD_CUM_BUTTON["active"]["hover"],
                    text=f"⚠ CUMs malos ({len(bad_cum_set)})  ✕"
                )
            else:
                self._bad_cum_btn.configure(
                    fg_color=BAD_CUM_BUTTON["warning"]["fg"],
                    hover_color=BAD_CUM_BUTTON["warning"]["hover"],
                    text=f"⚠ Ver CUMs malos ({len(bad_cum_set)})"
                )
        else:
            self._filter_bad_cum = False
            self._bad_cum_btn.configure(
                fg_color=BAD_CUM_BUTTON["inactive"]["fg"],
                hover_color=BAD_CUM_BUTTON["inactive"]["hover"],
                text="⚠ Ver CUMs malos"
            )

    def _get_visible_users(self) -> List[Dict[str, Any]]:
        """Devuelve la lista de usuarios visibles actualmente."""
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

    def get_duplicates_set(self) -> set:
        """Devuelve conjunto de documentos duplicados."""
        usuarios = self.data.get("usuarios", [])
        seen: Dict[str, int] = {}
        for u in usuarios:
            doc = str(u.get("numDocumentoIdentificacion") or "").strip()
            if doc:
                seen[doc] = seen.get(doc, 0) + 1
        return {d for d, cnt in seen.items() if cnt > 1}

    def highlight_duplicate_users(self):
        """Resalta usuarios duplicados en la tabla."""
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

    def _update_header_stats(self):
        """Actualiza las estadísticas del header."""
        users_count, vaccs_applied, total_billed, mismatch = self._calculate_stats()
        self.users_label_var.set(f"Pacientes: {users_count}")
        self.vaccines_label_var.set(f"Vacunas: {vaccs_applied}")
        self.total_label_var.set(f"Total facturado: ${total_billed:,}")
        self.mismatch_label_var.set(f"{'⚠ Desajustes VR: ' + str(mismatch) if mismatch > 0 else ''}")
        if mismatch > 0:
            self.status_var.set(f"Atención: {mismatch} desajuste(s) entre vrServicio y vrUnitMedicamento.")

    def _calculate_stats(self) -> Tuple[int, int, int, int]:
        """Calcula estadísticas de los datos."""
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

    def _apply_initial_corrections(self):
        """Aplica correcciones iniciales a los datos."""
        # Cerrar ventana de medicamentos si existe
        if hasattr(self, '_current_meds_window') and self._current_meds_window is not None:
            try:
                if self._current_meds_window.winfo_exists():
                    self._current_meds_window.destroy()
            except:
                pass
            self._current_meds_window = None
        
        usuarios = self.data.get("usuarios", [])
        for expected_idx, u in enumerate(usuarios, start=1):
            user_id = str(u.get("numDocumentoIdentificacion") or u.get("consecutivo") or expected_idx)
            if u.get("consecutivo") != expected_idx:
                old = u.get("consecutivo")
                u["consecutivo"] = expected_idx
                code = self.audit_service.make_change_code(user_id, "consecutivo")
                self.audit_service.record_audit(user_id, code, "consecutivo", old, expected_idx)
            original_dob = u.get("fechaNacimiento")
            parsed = parse_date_input(original_dob) if original_dob else None
            if parsed and parsed != original_dob:
                u["fechaNacimiento"] = parsed
                code = self.audit_service.make_change_code(user_id, "fechaNacimiento")
                self.audit_service.record_audit(user_id, code, "fechaNacimiento", original_dob, parsed)
            age = calc_age_from_ymd(u.get("fechaNacimiento")) if u.get("fechaNacimiento") else None
            exp_tipo_usuario = determine_tipo_usuario_by_age(age) if age is not None else None
            exp_tipo_doc = determine_tipo_documento_by_age(age) if age is not None else None
            if exp_tipo_usuario and u.get("tipoUsuario") != exp_tipo_usuario:
                old = u.get("tipoUsuario")
                u["tipoUsuario"] = exp_tipo_usuario
                code = self.audit_service.make_change_code(user_id, "tipoUsuario")
                self.audit_service.record_audit(user_id, code, "tipoUsuario", old, exp_tipo_usuario)
            if exp_tipo_doc and u.get("tipoDocumentoIdentificacion") != exp_tipo_doc:
                old = u.get("tipoDocumentoIdentificacion")
                u["tipoDocumentoIdentificacion"] = exp_tipo_doc
                code = self.audit_service.make_change_code(user_id, "tipoDocumentoIdentificacion")
                self.audit_service.record_audit(user_id, code, "tipoDocumentoIdentificacion", old, exp_tipo_doc)