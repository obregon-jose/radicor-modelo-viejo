"""Diálogo para mostrar resultados de validación."""
import tkinter as tk
from tkinter import ttk
import customtkinter as ctk
from typing import List


def show_validation_results(parent_widget, messages: List[str]):
    """Muestra los resultados de validación en una ventana."""
    dlg = ctk.CTkToplevel(parent_widget)
    dlg.title("Validación - Errores / Advertencias")
    dlg.geometry("820x500")
    frm = ttk.Frame(dlg)
    frm.pack(fill="both", expand=True, padx=8, pady=8)
    t = tk.Text(frm, wrap="word", font=("Courier", 10))
    t.insert("1.0", "\n".join(messages))
    t.config(state="disabled")
    t.pack(fill="both", expand=True)
    ctk.CTkButton(dlg, text="Cerrar", width=90, command=dlg.destroy).pack(pady=8)