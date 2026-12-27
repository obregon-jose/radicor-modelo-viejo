import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import pandas as pd
import requests
import json
import threading

from concurrent.futures import ThreadPoolExecutor


# Mantiene cookies y conexiones abiertas
session = requests.Session()

# =========================================================
# CONFIGURACIÓN API
# =========================================================

# URL LOGIN
LOGIN_URL = "https://carnet.ipspfarallones.com.co/login"

def login():

    """
    Hace login en API
    """

    # usuario = entry_usuario.get()
    # password = entry_password.get()

    headers = {
    "Accept": "application/json",
    "Content-Type": "application/json"
    }
    
    payload = {
        "usuario": "cordinadorse@ipspfarallones.com.co",  # usuario,
        "password": "Preventiva2025",#password
    }

    try:

        response = session.post(
            LOGIN_URL,
            headers=headers,
            json=payload,
            timeout=30
        )

        print(response)
        # LOGIN EXITOSO
        if response.status_code == 200:

            data = response.json()

            # CAMBIAR SEGÚN TU API
            token = data["token"]

            # guardar_token(token)

            print(token)
            # messagebox.showinfo(
            #     "Correcto",
            #     "Login exitoso"
            # )

        else:
            print("error")
            # messagebox.showerror(
            #     "Error",
            #     response.text
            # )

    except Exception as e:

        messagebox.showerror(
            "Error",
            str(e)
        )

login()