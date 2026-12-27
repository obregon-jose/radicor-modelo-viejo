import customtkinter as ctk
import pandas as pd
import json
from tkinter import filedialog, messagebox
from tkinter.ttk import Treeview

# =========================
# VISTA PRINCIPAL (UI/UX)
# =========================

class ProcedureCounterApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Conteo de procedimientos por paciente")
        self.geometry("650x500")
        ctk.set_appearance_mode("dark")
        
        # ============ Cabecera y botones ==============
        self.label = ctk.CTkLabel(self, text="Seleccione su archivo JSON de entrada", font=ctk.CTkFont(size=18, weight="bold"))
        self.label.pack(pady=14)

        self.button_open = ctk.CTkButton(self, text="Abrir archivo JSON", command=self.open_file)
        self.button_open.pack(pady=4)
        
        self.table_frame = ctk.CTkFrame(self)
        self.table_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        self.treeview = None  # Se creará después

        self.button_export = ctk.CTkButton(self, text="Exportar a Excel", command=self.export_excel, state="disabled")
        self.button_export.pack(pady=5)

        self.data = None  # Mantiene DataFrame con resultados

    def open_file(self):
        # Diálogo de selección de archivo JSON
        file_path = filedialog.askopenfilename(title="Selecciona un archivo JSON",
                                               filetypes=[("Archivos JSON", "*.json"), ("Todos los archivos", "*.*")])
        if not file_path:
            return
        try:
            # Lee y procesa el archivo
            with open(file_path, encoding='utf-8') as f:
                data_json = json.load(f)
            usuarios = data_json["usuarios"]

            rows = []
            for usuario in usuarios:
                tipo_doc = usuario['tipoDocumentoIdentificacion']
                num_doc = usuario['numDocumentoIdentificacion']
                n_procs = len(usuario['servicios'].get('procedimientos', []))
                rows.append({"Tipo de documento": tipo_doc, "Número de documento": num_doc, "Cantidad de procedimientos": n_procs})

            self.data = pd.DataFrame(rows)
            self.show_table(self.data)
            self.button_export.configure(state="normal")
            messagebox.showinfo("Archivo cargado", "Archivo procesado correctamente.")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo procesar el archivo: {e}")

    def show_table(self, df):
        # Borra tabla antigua si existe
        for widget in self.table_frame.winfo_children():
            widget.destroy()
        if df.empty:
            label = ctk.CTkLabel(self.table_frame, text="No hay datos para mostrar.", font=ctk.CTkFont(size=14))
            label.pack()
            return
        self.treeview = Treeview(self.table_frame, columns=list(df.columns), show="headings", height=15)
        for col in df.columns:
            self.treeview.heading(col, text=col)
            self.treeview.column(col, width=200, anchor="center")
        # Inserta los datos fila por fila
        for _, row in df.iterrows():
            self.treeview.insert("", "end", values=list(row))
        self.treeview.pack(fill="both", expand=True)

    def export_excel(self):
        # Diálogo de guardado de archivo Excel
        if self.data is None or self.data.empty:
            messagebox.showwarning("Sin datos", "No hay datos para exportar.")
            return
        file_path = filedialog.asksaveasfilename(defaultextension=".xlsx",
                                                 filetypes=[("Archivos Excel", "*.xlsx")],
                                                 title="Guardar como")
        if not file_path:
            return
        try:
            self.data.to_excel(file_path, index=False)
            messagebox.showinfo("Éxito", f"Excel guardado:\n{file_path}")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo exportar a Excel: {e}")

# =========================
# RUN APP
# =========================

if __name__ == "__main__":
    app = ProcedureCounterApp()
    app.mainloop()