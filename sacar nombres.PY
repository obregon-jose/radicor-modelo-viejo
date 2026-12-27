import tkinter as tk
from tkinter import filedialog, messagebox
from pathlib import Path
import pandas as pd


def generar_excel():
    # Seleccionar carpeta
    carpeta = filedialog.askdirectory(title="Seleccione la carpeta con los PDF")

    if not carpeta:
        return

    carpeta = Path(carpeta)

    # Buscar archivos PDF
    pdfs = sorted(carpeta.glob("*.pdf"))

    if not pdfs:
        messagebox.showwarning("Aviso", "No se encontraron archivos PDF.")
        return

    # Crear lista con los nombres (sin extensión)
    nombres = [pdf.stem for pdf in pdfs]

    # Crear DataFrame
    df = pd.DataFrame({
        "Nombre_Archivo": nombres
    })

    # Guardar Excel
    archivo_excel = carpeta / "Listado_PDF.xlsx"
    df.to_excel(archivo_excel, index=False)

    messagebox.showinfo(
        "Proceso terminado",
        f"Se encontraron {len(nombres)} archivos PDF.\n\n"
        f"El archivo Excel fue creado en:\n{archivo_excel}"
    )


# ---------------- Ventana ----------------
ventana = tk.Tk()
ventana.title("Listado de PDFs")
ventana.geometry("400x180")
ventana.resizable(False, False)

titulo = tk.Label(
    ventana,
    text="Exportar nombres de PDFs a Excel",
    font=("Arial", 14, "bold")
)
titulo.pack(pady=20)

boton = tk.Button(
    ventana,
    text="Seleccionar carpeta",
    font=("Arial", 12),
    width=25,
    command=generar_excel
)
boton.pack(pady=10)

ventana.mainloop()