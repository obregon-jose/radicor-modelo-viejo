import json
import pandas as pd
import tkinter as tk
from tkinter import filedialog, messagebox

def seleccionar_json():
    ruta = filedialog.askopenfilename(
        title="Seleccionar archivo JSON",
        filetypes=[("Archivos JSON", "*.json")]
    )
    if ruta:
        entry_json.delete(0, tk.END)
        entry_json.insert(0, ruta)

def guardar_excel():
    ruta = filedialog.asksaveasfilename(
        defaultextension=".xlsx",
        filetypes=[("Archivo Excel", "*.xlsx")],
        title="Guardar archivo Excel"
    )
    if ruta:
        entry_excel.delete(0, tk.END)
        entry_excel.insert(0, ruta)

def convertir():
    ruta_json = entry_json.get()
    ruta_excel = entry_excel.get()

    if not ruta_json or not ruta_excel:
        messagebox.showerror("Error", "Selecciona ambos archivos")
        return

    try:
        with open(ruta_json, "r", encoding="utf-8") as f:
            data = json.load(f)

        # 🔹 Extraer jornadas
        jornadas = data.get("jornadas", [])

        if not jornadas:
            messagebox.showwarning("Aviso", "No se encontraron datos en 'jornadas'")
            return

        # 🔹 Convertir a DataFrame
        df = pd.DataFrame(jornadas)

        # 🔹 Guardar a Excel
        df.to_excel(ruta_excel, index=False)

        messagebox.showinfo("Éxito", "Archivo convertido correctamente")

    except Exception as e:
        messagebox.showerror("Error", str(e))


# 🖥️ Interfaz
root = tk.Tk()
root.title("JSON a Excel")
root.geometry("500x200")

# JSON
tk.Label(root, text="Archivo JSON:").pack(pady=5)
entry_json = tk.Entry(root, width=60)
entry_json.pack()
tk.Button(root, text="Seleccionar JSON", command=seleccionar_json).pack(pady=5)

# Excel
tk.Label(root, text="Guardar Excel como:").pack(pady=5)
entry_excel = tk.Entry(root, width=60)
entry_excel.pack()
tk.Button(root, text="Guardar Excel", command=guardar_excel).pack(pady=5)

# Botón convertir
tk.Button(root, text="Convertir", command=convertir, bg="green", fg="white").pack(pady=10)

root.mainloop()