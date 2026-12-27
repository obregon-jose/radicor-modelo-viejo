import json
import tkinter as tk
from tkinter import filedialog, messagebox
from pathlib import Path

import pandas as pd


def procesar_json():
    # Seleccionar archivo JSON
    archivo_json = filedialog.askopenfilename(
        title="Seleccionar archivo JSON",
        filetypes=[
            ("Archivos JSON", "*.json"),
            ("Todos los archivos", "*.*")
        ]
    )

    if not archivo_json:
        return

    try:
        # Leer JSON
        with open(archivo_json, "r", encoding="utf-8") as archivo:
            data = json.load(archivo)

        resultados = []

        # Recorrer usuarios
        for usuario in data.get("usuarios", []):

            # Documento del usuario
            documento_usuario = usuario.get(
                "numDocumentoIdentificacion"
            )

            # Servicios del usuario
            servicios = usuario.get("servicios", {})

            # Recorrer cada tipo de servicio
            for tipo_servicio, registros in servicios.items():

                # Validar que sea una lista
                if not isinstance(registros, list):
                    continue

                # Recorrer servicios
                for servicio in registros:

                    if not isinstance(servicio, dict):
                        continue

                    # Valor del servicio
                    valor_servicio = servicio.get("vrServicio", 0)

                    # Agregar resultado
                    resultados.append({
                        "numDocumentoIdentificacion": documento_usuario,
                        "tipoServicio": tipo_servicio,
                        "vrServicio": valor_servicio
                    })

        # Validar si se encontraron datos
        if not resultados:
            messagebox.showwarning(
                "Sin resultados",
                "No se encontraron usuarios o servicios en el archivo JSON."
            )
            return

        # Crear DataFrame
        df = pd.DataFrame(resultados)

        # Convertir valor a número
        df["vrServicio"] = pd.to_numeric(
            df["vrServicio"],
            errors="coerce"
        ).fillna(0)

        # Nombre sugerido del Excel
        nombre_excel = (
            Path(archivo_json).stem +
            "_servicios.xlsx"
        )

        # Seleccionar ubicación para guardar
        archivo_excel = filedialog.asksaveasfilename(
            title="Guardar archivo Excel",
            initialfile=nombre_excel,
            defaultextension=".xlsx",
            filetypes=[
                ("Archivo Excel", "*.xlsx")
            ]
        )

        if not archivo_excel:
            return

        # Crear Excel
        with pd.ExcelWriter(
            archivo_excel,
            engine="xlsxwriter"
        ) as writer:

            df.to_excel(
                writer,
                index=False,
                sheet_name="Servicios"
            )

            workbook = writer.book
            worksheet = writer.sheets["Servicios"]

            # Formato moneda
            formato_moneda = workbook.add_format({
                "num_format": "$#,##0"
            })

            # Aplicar formato al valor
            columna_valor = df.columns.get_loc("vrServicio")

            worksheet.set_column(
                columna_valor,
                columna_valor,
                18,
                formato_moneda
            )

            # Ajustar ancho de columnas
            worksheet.set_column(0, 0, 28)
            worksheet.set_column(1, 1, 20)

            # Autofiltro
            worksheet.autofilter(
                0,
                0,
                len(df),
                len(df.columns) - 1
            )

        messagebox.showinfo(
            "Proceso terminado",
            f"Excel generado correctamente.\n\n"
            f"Registros: {len(df)}\n\n"
            f"Archivo:\n{archivo_excel}"
        )

    except json.JSONDecodeError:
        messagebox.showerror(
            "Error",
            "El archivo seleccionado no contiene un JSON válido."
        )

    except Exception as e:
        messagebox.showerror(
            "Error",
            f"Ocurrió un error:\n\n{e}"
        )


# -------------------------------------------------
# INTERFAZ TKINTER
# -------------------------------------------------

ventana = tk.Tk()

ventana.title("Convertir JSON a Excel")
ventana.geometry("500x250")
ventana.resizable(False, False)

titulo = tk.Label(
    ventana,
    text="Consulta de servicios desde JSON",
    font=("Arial", 16, "bold")
)

titulo.pack(pady=30)

descripcion = tk.Label(
    ventana,
    text=(
        "Seleccione un archivo JSON para extraer\n"
        "los documentos y valores de los servicios."
    ),
    font=("Arial", 11)
)

descripcion.pack(pady=10)

boton = tk.Button(
    ventana,
    text="SELECCIONAR JSON",
    command=procesar_json,
    font=("Arial", 11, "bold"),
    width=25,
    height=2
)

boton.pack(pady=25)

ventana.mainloop()