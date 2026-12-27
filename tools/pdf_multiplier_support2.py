import os
import re
import shutil
from typing import Optional, List, Dict

import customtkinter as ctk
import fitz  # PyMuPDF
from tkinter import filedialog, messagebox


def clean_filename(name: str) -> str:
    """Elimina caracteres no permitidos en nombres de archivo."""
    name = re.sub(r'[\\/*?:"<>|]', "", name)
    return name.strip()


class CTkTextboxWithPlaceholder(ctk.CTkTextbox):
    """Textbox de CustomTkinter con texto de ayuda."""

    def __init__(
        self,
        master,
        placeholder_text="",
        placeholder_color="gray50",
        **kwargs
    ):
        super().__init__(master, **kwargs)

        self.placeholder_text = placeholder_text
        self.placeholder_color = placeholder_color
        self.default_color = self._text_color
        self.is_placeholder_active = False

        self._show_placeholder()

        self.bind("<FocusIn>", self._on_focus_in)
        self.bind("<FocusOut>", self._on_focus_out)
        self.bind("<Button-1>", self._on_click)
        self.bind("<Key>", self._on_key_press)

    def _show_placeholder(self):
        self.delete("1.0", "end")
        self.insert("1.0", self.placeholder_text)
        self.configure(text_color=self.placeholder_color)
        self.is_placeholder_active = True

    def _hide_placeholder(self):
        if self.is_placeholder_active:
            self.delete("1.0", "end")
            self.configure(text_color=self.default_color)
            self.is_placeholder_active = False

    def _on_click(self, event=None):
        if self.is_placeholder_active:
            self._hide_placeholder()

    def _on_focus_in(self, event=None):
        if self.is_placeholder_active:
            self._hide_placeholder()

    def _on_focus_out(self, event=None):
        if not self.get("1.0", "end").strip():
            self._show_placeholder()

    def _on_key_press(self, event=None):
        if self.is_placeholder_active:
            self._hide_placeholder()

    def get_content(self) -> str:
        if self.is_placeholder_active:
            return ""

        return self.get("1.0", "end").strip()

    def clear(self):
        self.is_placeholder_active = False
        self.delete("1.0", "end")
        self._show_placeholder()


class PDFMultiplierSupportApp(ctk.CTkFrame):
    """
    Divide un PDF de varias páginas.

    Cada línea corresponde a una página original:

        Línea 1 -> Página 1
        Línea 2 -> Página 2
        Línea 3 -> Página 3

    El multiplicador permite repetir cada página entre 1 y 10 veces.

    Ejemplo:

        PDF = 3 páginas
        Multiplicador = 3

        Resultado:
        Página 1 -> 3 copias
        Página 2 -> 3 copias
        Página 3 -> 3 copias
    """

    def __init__(self, master, go_home=None):
        super().__init__(master)

        self.pdf_path: Optional[str] = None
        self.last_operation: Optional[Dict] = None

        self._create_widgets()

    # =========================================================
    # INTERFAZ
    # =========================================================

    def _create_widgets(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._build_top_panel()
        self._build_main_panel()
        self._build_log_panel()

    def _build_top_panel(self):
        panel = ctk.CTkFrame(self)

        panel.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=6,
            pady=6
        )

        panel.grid_columnconfigure(1, weight=1)

        # =====================================================
        # PDF
        # =====================================================

        ctk.CTkLabel(
            panel,
            text="PDF:",
            width=60,
            anchor="w",
            font=ctk.CTkFont(weight="bold")
        ).grid(
            row=0,
            column=0,
            padx=(6, 4),
            pady=4,
            sticky="w"
        )

        self.pdf_entry = ctk.CTkEntry(
            panel,
            placeholder_text="Selecciona el archivo PDF"
        )

        self.pdf_entry.grid(
            row=0,
            column=1,
            padx=4,
            pady=4,
            sticky="ew"
        )

        ctk.CTkButton(
            panel,
            text="Seleccionar PDF",
            width=130,
            command=self._on_select_pdf
        ).grid(
            row=0,
            column=2,
            padx=(4, 6),
            pady=4
        )

        # =====================================================
        # CARPETA DE SALIDA
        # =====================================================

        ctk.CTkLabel(
            panel,
            text="Salida:",
            width=60,
            anchor="w",
            font=ctk.CTkFont(weight="bold")
        ).grid(
            row=1,
            column=0,
            padx=(6, 4),
            pady=4,
            sticky="w"
        )

        self.output_entry = ctk.CTkEntry(
            panel,
            placeholder_text="Carpeta de salida (opcional)"
        )

        self.output_entry.grid(
            row=1,
            column=1,
            padx=4,
            pady=4,
            sticky="ew"
        )

        ctk.CTkButton(
            panel,
            text="Seleccionar",
            width=130,
            command=self._on_select_output
        ).grid(
            row=1,
            column=2,
            padx=(4, 6),
            pady=4
        )

        # =====================================================
        # PREFIJO
        # =====================================================

        ctk.CTkLabel(
            panel,
            text="Prefijo:",
            width=60,
            anchor="w",
            font=ctk.CTkFont(weight="bold")
        ).grid(
            row=2,
            column=0,
            padx=(6, 4),
            pady=4,
            sticky="w"
        )

        self.prefix_entry = ctk.CTkEntry(panel)

        self.prefix_entry.grid(
            row=2,
            column=1,
            columnspan=2,
            padx=4,
            pady=4,
            sticky="ew"
        )

        self.prefix_entry.insert(
            0,
            "CRC_900895359_IPSP_"
        )

        # =====================================================
        # MULTIPLICADOR
        # =====================================================

        ctk.CTkLabel(
            panel,
            text="Copias:",
            width=60,
            anchor="w",
            font=ctk.CTkFont(weight="bold")
        ).grid(
            row=3,
            column=0,
            padx=(6, 4),
            pady=4,
            sticky="w"
        )

        self.multiplier_var = ctk.StringVar(
            value="1"
        )

        self.multiplier_menu = ctk.CTkOptionMenu(
            panel,
            variable=self.multiplier_var,
            values=[
                str(i)
                for i in range(1, 11)
            ],
            command=self._on_multiplier_change
        )

        self.multiplier_menu.grid(
            row=3,
            column=1,
            padx=4,
            pady=4,
            sticky="w"
        )

        self.multiplier_info_lbl = ctk.CTkLabel(
            panel,
            text="Cada página se generará 1 vez.",
            text_color="gray",
            anchor="w"
        )

        self.multiplier_info_lbl.grid(
            row=3,
            column=2,
            padx=(4, 6),
            pady=4,
            sticky="w"
        )

        # =====================================================
        # BOTONES
        # =====================================================

        btn_frame = ctk.CTkFrame(
            panel,
            fg_color="transparent"
        )

        btn_frame.grid(
            row=4,
            column=0,
            columnspan=3,
            sticky="ew",
            padx=6,
            pady=(4, 6)
        )

        btn_frame.grid_columnconfigure(
            (0, 1, 2),
            weight=1
        )

        self.process_btn = ctk.CTkButton(
            btn_frame,
            text="📄 Separar PDF",
            command=self._on_process,
            fg_color="#1f6feb"
        )

        self.process_btn.grid(
            row=0,
            column=0,
            padx=4,
            pady=4,
            sticky="ew"
        )

        self.undo_btn = ctk.CTkButton(
            btn_frame,
            text="↶ Deshacer",
            command=self._on_undo,
            fg_color="#f0ad4e",
            text_color="black",
            state="disabled"
        )

        self.undo_btn.grid(
            row=0,
            column=1,
            padx=4,
            pady=4,
            sticky="ew"
        )

        self.clear_btn = ctk.CTkButton(
            btn_frame,
            text="🧹 Limpiar",
            command=self._on_clear,
            fg_color="#e74c3c"
        )

        self.clear_btn.grid(
            row=0,
            column=2,
            padx=4,
            pady=4,
            sticky="ew"
        )

    def _build_main_panel(self):
        panel = ctk.CTkFrame(self)

        panel.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=6,
            pady=(0, 6)
        )

        panel.grid_columnconfigure(0, weight=1)
        panel.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(
            panel,
            fg_color="transparent"
        )

        header.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=6,
            pady=(6, 4)
        )

        header.grid_columnconfigure(0, weight=1)

        self.file_name_lbl = ctk.CTkLabel(
            header,
            text="📄 Ningún archivo seleccionado",
            text_color="gray",
            anchor="w",
            font=ctk.CTkFont(size=12)
        )

        self.file_name_lbl.grid(
            row=0,
            column=0,
            sticky="w"
        )

        self.counter_lbl = ctk.CTkLabel(
            header,
            text="0 nombres",
            text_color="gray",
            anchor="e"
        )

        self.counter_lbl.grid(
            row=0,
            column=1,
            sticky="e",
            padx=(10, 0)
        )

        placeholder = (
            "INGRESA UN NOMBRE POR CADA PÁGINA DEL PDF.\n\n"
            "Ejemplo: si el PDF tiene 3 páginas, escribe 3 líneas:\n\n"
            "CC123456789\n"
            "TI987654321\n"
            "RC456789123\n\n"
            "Página 1 → CC123456789\n"
            "Página 2 → TI987654321\n"
            "Página 3 → RC456789123\n\n"
            "La cantidad de COPIAS se selecciona arriba."
        )

        self.names_textbox = CTkTextboxWithPlaceholder(
            panel,
            placeholder_text=placeholder,
            placeholder_color="gray50",
            font=ctk.CTkFont(
                family="Consolas",
                size=12
            )
        )

        self.names_textbox.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=6,
            pady=(0, 6)
        )

        self.names_textbox.bind(
            "<KeyRelease>",
            self._update_counter
        )

    def _build_log_panel(self):
        panel = ctk.CTkFrame(self)

        panel.grid(
            row=2,
            column=0,
            sticky="ew",
            padx=6,
            pady=(0, 6)
        )

        panel.grid_columnconfigure(
            0,
            weight=1
        )

        ctk.CTkLabel(
            panel,
            text="📋 Registro de operaciones",
            font=ctk.CTkFont(weight="bold"),
            anchor="w"
        ).grid(
            row=0,
            column=0,
            sticky="w",
            padx=6,
            pady=(6, 2)
        )

        self.log_text = ctk.CTkTextbox(
            panel,
            height=120,
            font=ctk.CTkFont(
                family="Consolas",
                size=11
            )
        )

        self.log_text.grid(
            row=1,
            column=0,
            sticky="ew",
            padx=6,
            pady=(0, 6)
        )

        self.log_text.configure(
            state="disabled"
        )

        self._log(
            "INFO",
            "Listo para comenzar."
        )

    # =========================================================
    # UTILIDADES
    # =========================================================

    def _log(self, level: str, message: str):
        colors = {
            "INFO": "#7f8c8d",
            "OK": "#27ae60",
            "WARNING": "#f39c12",
            "ERROR": "#e74c3c"
        }

        self.log_text.configure(
            state="normal"
        )

        self.log_text.insert(
            "end",
            f"[{level}] {message}\n"
        )

        last_line = self.log_text.index(
            "end-2l"
        )

        self.log_text.tag_add(
            level,
            last_line,
            "end-1c"
        )

        self.log_text.tag_config(
            level,
            foreground=colors.get(
                level,
                "white"
            )
        )

        self.log_text.see("end")

        self.log_text.configure(
            state="disabled"
        )

        self.update_idletasks()

    def _get_backup_path(self, original_path: str) -> str:
        base = (
            original_path +
            ".pdf_multiplier_backup"
        )

        backup = base
        counter = 1

        while os.path.exists(backup):
            backup = (
                f"{base}_{counter}"
            )

            counter += 1

        return backup

    def _get_names_list(self) -> List[str]:
        text = self.names_textbox.get_content()

        if not text:
            return []

        return [
            line.strip()
            for line in text.splitlines()
            if line.strip()
        ]

    def _get_multiplier(self) -> int:
        try:
            value = int(
                self.multiplier_var.get()
            )

            if value < 1:
                return 1

            if value > 10:
                return 10

            return value

        except Exception:
            return 1

    # =========================================================
    # MULTIPLICADOR
    # =========================================================

    def _on_multiplier_change(self, value):
        multiplier = self._get_multiplier()

        if multiplier == 1:
            text = (
                "Cada página se generará 1 vez."
            )
        else:
            text = (
                f"Cada página se generará "
                f"{multiplier} veces."
            )

        self.multiplier_info_lbl.configure(
            text=text
        )

        self._update_counter()

    # =========================================================
    # PDF
    # =========================================================

    def _on_select_pdf(self):
        path = filedialog.askopenfilename(
            title="Seleccionar PDF",
            filetypes=[
                ("Archivos PDF", "*.pdf")
            ]
        )

        if not path:
            return

        self.pdf_path = path

        self.pdf_entry.delete(
            0,
            "end"
        )

        self.pdf_entry.insert(
            0,
            path
        )

        file_name = os.path.basename(path)

        self.file_name_lbl.configure(
            text=f"📄 {file_name}",
            text_color="white"
        )

        if not self.output_entry.get().strip():
            self.output_entry.delete(
                0,
                "end"
            )

            self.output_entry.insert(
                0,
                os.path.dirname(path)
            )

        try:
            doc = fitz.open(path)

            total_pages = len(doc)

            doc.close()

            self._log(
                "INFO",
                f"PDF seleccionado: "
                f"{file_name} — "
                f"{total_pages} página(s)."
            )

            self.counter_lbl.configure(
                text=f"0 / {total_pages} nombres",
                text_color="gray"
            )

        except Exception as e:
            self._log(
                "ERROR",
                f"No se pudo leer el PDF: {e}"
            )

            messagebox.showerror(
                "PDF inválido",
                f"No se pudo abrir el PDF:\n\n{e}"
            )

    def _on_select_output(self):
        folder = filedialog.askdirectory(
            title="Seleccionar carpeta de salida"
        )

        if folder:
            self.output_entry.delete(
                0,
                "end"
            )

            self.output_entry.insert(
                0,
                folder
            )

            self._log(
                "INFO",
                f"Carpeta de salida: {folder}"
            )

    # =========================================================
    # CONTADOR
    # =========================================================

    def _update_counter(self, event=None):
        names = self._get_names_list()
        count = len(names)

        try:
            pdf_path = self.pdf_entry.get().strip()

            if pdf_path and os.path.isfile(pdf_path):

                doc = fitz.open(pdf_path)

                total_pages = len(doc)

                doc.close()

                if count == total_pages and total_pages > 0:
                    color = "green"

                elif count > total_pages:
                    color = "red"

                else:
                    color = "orange"

                multiplier = self._get_multiplier()

                total_outputs = (
                    total_pages * multiplier
                )

                self.counter_lbl.configure(
                    text=(
                        f"{count} / {total_pages} nombres"
                        f"  |  "
                        f"{total_outputs} PDFs"
                    ),
                    text_color=color
                )

                return

        except Exception:
            pass

        self.counter_lbl.configure(
            text=(
                f"{count} nombre"
                f"{'s' if count != 1 else ''}"
            ),
            text_color=(
                "gray"
                if count == 0
                else "green"
            )
        )

    # =========================================================
    # LIMPIAR
    # =========================================================

    def _on_clear(self):
        self.names_textbox.clear()

        self._update_counter()

        self._log(
            "INFO",
            "Lista de nombres limpiada."
        )

    # =========================================================
    # PROCESAR
    # =========================================================

    def _on_process(self):
        pdf_path = self.pdf_entry.get().strip()

        output_dir = (
            self.output_entry.get().strip()
        )

        prefix = (
            self.prefix_entry.get().strip()
        )

        names = self._get_names_list()

        multiplier = self._get_multiplier()

        # =====================================================
        # VALIDACIONES
        # =====================================================

        if not pdf_path:
            messagebox.showerror(
                "Error",
                "No se ha seleccionado un PDF."
            )

            self._log(
                "ERROR",
                "No se ha seleccionado un PDF."
            )

            return

        if not os.path.isfile(pdf_path):
            messagebox.showerror(
                "Error",
                "El archivo PDF no existe."
            )

            self._log(
                "ERROR",
                f"El archivo no existe: {pdf_path}"
            )

            return

        if not names:
            messagebox.showerror(
                "Error",
                "Debes ingresar al menos un nombre."
            )

            self._log(
                "ERROR",
                "Debes ingresar al menos un nombre."
            )

            return

        if not prefix:
            messagebox.showerror(
                "Error",
                "Debes ingresar un prefijo."
            )

            self._log(
                "ERROR",
                "El prefijo está vacío."
            )

            return

        if not output_dir:
            output_dir = os.path.dirname(
                pdf_path
            )

        if not os.path.isdir(output_dir):

            try:
                os.makedirs(
                    output_dir,
                    exist_ok=True
                )

                self._log(
                    "INFO",
                    f"Carpeta creada: {output_dir}"
                )

            except Exception as e:

                messagebox.showerror(
                    "Error",
                    f"No se pudo crear la carpeta de salida:\n{e}"
                )

                self._log(
                    "ERROR",
                    f"No se pudo crear la carpeta: {e}"
                )

                return

        doc = None
        backup_path = None
        created_files = []

        try:

            # =================================================
            # ABRIR PDF
            # =================================================

            doc = fitz.open(pdf_path)

            total_pages = len(doc)

            self._log(
                "INFO",
                f"PDF cargado correctamente: "
                f"{total_pages} página(s)."
            )

            self._log(
                "INFO",
                f"Multiplicador seleccionado: "
                f"{multiplier}x."
            )

            # =================================================
            # VALIDAR CANTIDAD DE NOMBRES
            # =================================================

            if len(names) != total_pages:

                doc.close()
                doc = None

                messagebox.showerror(
                    "Cantidad incorrecta",
                    f"El PDF tiene {total_pages} página(s), "
                    f"pero ingresaste {len(names)} nombre(s).\n\n"
                    "Debes ingresar exactamente un nombre "
                    "por cada página."
                )

                self._log(
                    "ERROR",
                    f"Cantidad incorrecta: "
                    f"{total_pages} páginas / "
                    f"{len(names)} nombres."
                )

                return

            # =================================================
            # LIMPIAR NOMBRES
            # =================================================

            cleaned_names = []

            for page_number, name in enumerate(
                names,
                start=1
            ):

                clean_name = clean_filename(
                    name
                )

                if not clean_name:

                    raise ValueError(
                        f"El nombre de la página "
                        f"{page_number} no es válido."
                    )

                cleaned_names.append(
                    clean_name
                )

            # =================================================
            # CREAR RESPALDO
            # =================================================

            backup_path = self._get_backup_path(
                pdf_path
            )

            shutil.copy2(
                pdf_path,
                backup_path
            )

            self._log(
                "INFO",
                "Respaldo del PDF original creado."
            )

            # =================================================
            # CREAR PDFs
            # =================================================

            total_created = (
                total_pages * multiplier
            )

            self._log(
                "INFO",
                f"Se crearán {total_created} "
                f"PDFs en total."
            )

            global_file_number = 0

            for page_index, clean_name in enumerate(
                cleaned_names
            ):

                page_number = page_index + 1

                # -------------------------------------------------
                # REPETIR LA MISMA PÁGINA
                # -------------------------------------------------

                for copy_number in range(
                    1,
                    multiplier + 1
                ):

                    global_file_number += 1

                    # =============================================
                    # NOMBRE DEL ARCHIVO
                    # =============================================

                    if multiplier == 1:

                        file_name = (
                            f"{prefix}"
                            f"{clean_name}.pdf"
                        )

                    else:

                        file_name = (
                            f"{prefix}"
                            f"{clean_name}"
                            f"_{copy_number}.pdf"
                        )

                    file_path = os.path.join(
                        output_dir,
                        file_name
                    )

                    # =============================================
                    # EVITAR SOBRESCRIBIR
                    # =============================================

                    counter = 1

                    original_file_name = file_name

                    while os.path.exists(
                        file_path
                    ):

                        name_without_ext = os.path.splitext(
                            original_file_name
                        )[0]

                        file_name = (
                            f"{name_without_ext}"
                            f" ({counter}).pdf"
                        )

                        file_path = os.path.join(
                            output_dir,
                            file_name
                        )

                        counter += 1

                    # =============================================
                    # CREAR PDF DE UNA SOLA PÁGINA
                    # =============================================

                    page_pdf = fitz.open()

                    try:

                        page_pdf.insert_pdf(
                            doc,
                            from_page=page_index,
                            to_page=page_index
                        )

                        page_pdf.save(
                            file_path
                        )

                    finally:

                        page_pdf.close()

                    created_files.append(
                        file_path
                    )

                    self._log(
                        "OK",
                        f"[{global_file_number}/"
                        f"{total_created}] "
                        f"Página {page_number} "
                        f"copia {copy_number}/{multiplier} "
                        f"→ {file_name}"
                    )

            # =================================================
            # CERRAR ORIGINAL
            # =================================================

            doc.close()
            doc = None

            # =================================================
            # ELIMINAR ORIGINAL
            # SOLO SI TODO SALIÓ BIEN
            # =================================================

            os.remove(
                pdf_path
            )

            self._log(
                "WARNING",
                "PDF original eliminado: "
                f"{os.path.basename(pdf_path)}"
            )

            # =================================================
            # GUARDAR OPERACIÓN PARA DESHACER
            # =================================================

            self.last_operation = {

                "original_path":
                    pdf_path,

                "output_dir":
                    output_dir,

                "created_files":
                    created_files.copy(),

                "backup_path":
                    backup_path
            }

            self.undo_btn.configure(
                state="normal"
            )

            self._log(
                "OK",
                f"✅ Proceso completado: "
                f"{len(created_files)} "
                f"archivos creados."
            )

            messagebox.showinfo(
                "Proceso completado",
                f"Proceso terminado correctamente.\n\n"
                f"Páginas originales: {total_pages}\n"
                f"Copias por página: {multiplier}\n"
                f"PDFs creados: {len(created_files)}\n\n"
                f"El PDF original fue respaldado "
                f"y eliminado."
            )

        except Exception as e:

            # =================================================
            # CERRAR DOCUMENTO
            # =================================================

            if doc is not None:

                try:
                    doc.close()

                except Exception:
                    pass

            # =================================================
            # ELIMINAR ARCHIVOS CREADOS
            # =================================================

            for file_path in created_files:

                try:

                    if os.path.isfile(
                        file_path
                    ):

                        os.remove(
                            file_path
                        )

                except Exception:
                    pass

            # =================================================
            # RESTAURAR ORIGINAL
            # =================================================

            if (
                backup_path
                and os.path.isfile(
                    backup_path
                )
            ):

                try:

                    if not os.path.isfile(
                        pdf_path
                    ):

                        shutil.copy2(
                            backup_path,
                            pdf_path
                        )

                except Exception:
                    pass

                try:

                    os.remove(
                        backup_path
                    )

                except Exception:
                    pass

            messagebox.showerror(
                "Error",
                f"Error durante el proceso:\n\n{e}"
            )

            self._log(
                "ERROR",
                f"Error durante el proceso: {e}"
            )

    # =========================================================
    # DESHACER
    # =========================================================

    def _on_undo(self):
        """
        Restaura el PDF original completo
        y elimina todos los PDFs separados.
        """

        if not self.last_operation:

            self._log(
                "WARNING",
                "No hay operación para deshacer."
            )

            return

        original_path = (
            self.last_operation.get(
                "original_path"
            )
        )

        created_files = (
            self.last_operation.get(
                "created_files",
                []
            )
        )

        backup_path = (
            self.last_operation.get(
                "backup_path"
            )
        )

        if not original_path:

            self._log(
                "ERROR",
                "No se encontró la ruta "
                "del PDF original."
            )

            return

        self._log(
            "INFO",
            "Iniciando operación de deshacer..."
        )

        try:

            # =================================================
            # RESTAURAR PDF ORIGINAL
            # =================================================

            if (
                backup_path
                and os.path.isfile(
                    backup_path
                )
            ):

                if os.path.isfile(
                    original_path
                ):

                    os.remove(
                        original_path
                    )

                shutil.copy2(
                    backup_path,
                    original_path
                )

                self._log(
                    "OK",
                    "PDF original completo restaurado."
                )

                try:

                    os.remove(
                        backup_path
                    )

                except Exception:
                    pass

            elif not os.path.isfile(
                original_path
            ):

                messagebox.showerror(
                    "Error",
                    "No se encontró el respaldo "
                    "del PDF original."
                )

                self._log(
                    "ERROR",
                    "No se encontró el respaldo "
                    "del PDF original."
                )

                return

            # =================================================
            # ELIMINAR TODOS LOS PDFs CREADOS
            # =================================================

            deleted = 0

            for file_path in created_files:

                if os.path.isfile(
                    file_path
                ):

                    try:

                        os.remove(
                            file_path
                        )

                        deleted += 1

                    except Exception as e:

                        self._log(
                            "WARNING",
                            f"No se pudo eliminar "
                            f"{os.path.basename(file_path)}: "
                            f"{e}"
                        )

            self._log(
                "OK",
                f"Eliminados {deleted} "
                "archivos separados."
            )

            # =================================================
            # LIMPIAR OPERACIÓN
            # =================================================

            self.last_operation = None

            self.undo_btn.configure(
                state="disabled"
            )

            # =================================================
            # ACTUALIZAR INTERFAZ
            # =================================================

            self.pdf_entry.delete(
                0,
                "end"
            )

            self.pdf_entry.insert(
                0,
                original_path
            )

            self.file_name_lbl.configure(
                text=(
                    f"📄 "
                    f"{os.path.basename(original_path)}"
                ),
                text_color="white"
            )

            self._log(
                "OK",
                "✅ Operación de deshacer completada."
            )

            messagebox.showinfo(
                "Deshacer",
                "El PDF original fue restaurado "
                "correctamente y los archivos "
                "generados fueron eliminados."
            )

        except Exception as e:

            messagebox.showerror(
                "Error",
                "No se pudo deshacer "
                f"la operación:\n\n{e}"
            )

            self._log(
                "ERROR",
                f"Error al deshacer: {e}"
            )


# =============================================================
# EJECUTAR
# =============================================================

if __name__ == "__main__":

    root = ctk.CTk()

    root.title(
        "PDF por páginas"
    )

    root.geometry(
        "800x750"
    )

    root.minsize(
        700,
        650
    )

    app = PDFMultiplierSupportApp(
        root
    )

    app.pack(
        fill="both",
        expand=True
    )

    root.mainloop()
