# =========================================================
# IMPORTACIONES
# =========================================================

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import pandas as pd
import requests
import json
import threading

from concurrent.futures import ThreadPoolExecutor


# =========================================================
# CONFIGURACIÓN API
# =========================================================

# URL LOGIN
LOGIN_URL = "https://carnet.ipspfarallones.com.co/login"

# URL VALIDAR USUARIO
VALIDAR_URL = "https://carnet.ipspfarallones.com.co/api/clientes?docName="
VALIDAR_URL_END ="&mayor_de=&menor_de="

# URL CREAR USUARIO
CREAR_URL = "https://carnet.ipspfarallones.com.co/clientes"

# ARCHIVO DONDE SE GUARDA TOKEN
TOKEN_FILE = "token.json"

# CANTIDAD DE HILOS SIMULTÁNEOS
MAX_WORKERS = 10


# =========================================================
# VARIABLES GLOBALES
# =========================================================

# DATAFRAME GLOBAL
df = pd.DataFrame()

# SESIÓN HTTP
# Mantiene cookies y conexiones abiertas
session = requests.Session()

# LOCK PARA HILOS
lock = threading.Lock()


# =========================================================
# GUARDAR TOKEN
# =========================================================

def guardar_token(token):

    """
    Guarda token en archivo JSON
    """

    with open(TOKEN_FILE, "w") as archivo:

        json.dump(
            {"token": token},
            archivo
        )


# =========================================================
# CARGAR TOKEN
# =========================================================

def cargar_token():

    """
    Lee token guardado
    """

    try:

        with open(TOKEN_FILE, "r") as archivo:

            data = json.load(archivo)

            return data.get("token")

    except:

        return None


# =========================================================
# LOGIN
# =========================================================

def login():

    """
    Hace login en API
    """

    # usuario = entry_usuario.get()
    # password = entry_password.get()

    payload = {
        "usuario": "cordinadorse@ipspfarallones.com.co",  # usuario,
        "password": "Preventiva2025",#password
    }

    try:

        response = session.post(
            LOGIN_URL,
            json=payload,
            timeout=30
        )

        # LOGIN EXITOSO
        if response.status_code == 200:

            data = response.json()

            # CAMBIAR SEGÚN TU API
            token = data["token"]

            guardar_token(token)

            print("ok")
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


# =========================================================
# CARGAR EXCEL
# =========================================================

def cargar_excel():

    """
    Abre archivo Excel y carga DataFrame
    """

    global df

    archivo = filedialog.askopenfilename(
        filetypes=[
            ("Excel", "*.xlsx")
        ]
    )

    if not archivo:
        return

    try:

        # LEER EXCEL
        df = pd.read_excel(archivo)

        # LIMPIAR NULOS
        df = df.fillna("")

        # AGREGAR COLUMNA ESTADO
        df["estado"] = "PENDIENTE"

        # MOSTRAR TABLA
        mostrar_dataframe(df)

        messagebox.showinfo(
            "Correcto",
            "Excel cargado"
        )

    except Exception as e:

        messagebox.showerror(
            "Error",
            str(e)
        )


# =========================================================
# MOSTRAR DATAFRAME
# =========================================================

def mostrar_dataframe(dataframe):

    """
    Muestra DataFrame en Treeview
    """

    # LIMPIAR TABLA
    tree.delete(*tree.get_children())

    # DEFINIR COLUMNAS
    tree["columns"] = list(dataframe.columns)

    tree["show"] = "headings"

    # CREAR HEADERS
    for columna in dataframe.columns:

        tree.heading(
            columna,
            text=columna
        )

        tree.column(
            columna,
            width=120
        )

    # INSERTAR FILAS
    for _, fila in dataframe.iterrows():

        tree.insert(
            "",
            tk.END,
            values=list(fila)
        )


# =========================================================
# ACTUALIZAR ESTADO VISUAL
# =========================================================

def actualizar_estado(index, estado):

    """
    Actualiza tabla y DataFrame
    """

    global df

    df.at[index, "estado"] = estado

    def update_ui():

        try:

            item_id = tree.get_children()[index]

            valores = list(
                tree.item(item_id, "values")
            )

            # CAMBIAR ÚLTIMA COLUMNA
            valores[-1] = estado

            tree.item(
                item_id,
                values=valores
            )

        except:
            pass

    # IMPORTANTE:
    # Tkinter NO es thread-safe
    root.after(0, update_ui)


# =========================================================
# VALIDAR USUARIO
# =========================================================

def usuario_existe(documento):

    """
    Consulta si usuario existe
    """

    token = cargar_token()

    headers = {
        "Authorization": f"Bearer {token}"
    }

    try:

        response = session.get(
            f"{VALIDAR_URL}/{documento}",
            headers=headers,
            timeout=30
        )

        if response.status_code == 200:

            data = response.json()

            # AJUSTAR SEGÚN RESPUESTA API
            return data["existe"]

        return False

    except:

        return False


# =========================================================
# CREAR USUARIO
# =========================================================

def crear_usuario(payload):

    """
    Envía usuario a API
    """

    token = cargar_token()

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

    response = session.post(
        CREAR_URL,
        json=payload,
        headers=headers,
        timeout=30
    )

    return response


# =========================================================
# PROCESAR FILA
# =========================================================

def procesar_fila(index, fila):

    """
    Procesa una fila:
    1. valida existencia
    2. si NO existe -> crea
    """

    try:

        documento = str(
            fila["documento"]
        )

        actualizar_estado(
            index,
            "VALIDANDO"
        )

        # =====================================
        # VALIDAR SI EXISTE
        # =====================================

        existe = usuario_existe(documento)

        if existe:

            actualizar_estado(
                index,
                "YA EXISTE"
            )

            return

        # =====================================
        # CREAR PAYLOAD
        # =====================================

        payload = {

            "documento": documento,

            "nombre": fila["nombre"],

            "vacuna": fila["vacuna"]

        }

        actualizar_estado(
            index,
            "ENVIANDO"
        )

        # =====================================
        # CREAR USUARIO
        # =====================================

        response = crear_usuario(payload)

        # =====================================
        # RESPUESTA
        # =====================================

        if response.status_code in [200, 201]:

            actualizar_estado(
                index,
                "ENVIADO"
            )

        else:

            actualizar_estado(
                index,
                f"ERROR {response.status_code}"
            )

    except Exception as e:

        actualizar_estado(
            index,
            f"ERROR {str(e)}"
        )


# =========================================================
# ENVÍO MASIVO
# =========================================================

def enviar_datos():

    """
    Procesa Excel simultáneamente
    """

    global df

    # VALIDAR LOGIN
    token = cargar_token()

    if not token:

        messagebox.showerror(
            "Error",
            "Debe iniciar sesión"
        )

        return

    # VALIDAR DATAFRAME
    if df.empty:

        messagebox.showerror(
            "Error",
            "Debe cargar Excel"
        )

        return

    # DESACTIVAR BOTÓN
    btn_enviar.config(
        state="disabled"
    )

    # HILO PARA NO BLOQUEAR UI
    threading.Thread(
        target=procesamiento_concurrente
    ).start()


# =========================================================
# PROCESAMIENTO CONCURRENTE
# =========================================================

def procesamiento_concurrente():

    """
    Ejecuta múltiples procesos simultáneos
    """

    global df

    try:

        # THREADPOOL
        with ThreadPoolExecutor(
            max_workers=MAX_WORKERS
        ) as executor:

            # RECORRER DATAFRAME
            for index, fila in df.iterrows():

                executor.submit(
                    procesar_fila,
                    index,
                    fila
                )

        # FINALIZADO
        root.after(
            0,
            lambda: messagebox.showinfo(
                "Correcto",
                "Proceso finalizado"
            )
        )

    finally:

        # ACTIVAR BOTÓN
        root.after(
            0,
            lambda: btn_enviar.config(
                state="normal"
            )
        )


# =========================================================
# EXPORTAR RESULTADOS
# =========================================================

def exportar_resultados():

    """
    Exporta resultado final
    """

    global df

    archivo = filedialog.asksaveasfilename(
        defaultextension=".xlsx"
    )

    if not archivo:
        return

    try:

        df.to_excel(
            archivo,
            index=False
        )

        messagebox.showinfo(
            "Correcto",
            "Archivo exportado"
        )

    except Exception as e:

        messagebox.showerror(
            "Error",
            str(e)
        )


# =========================================================
# INTERFAZ TKINTER
# =========================================================

root = tk.Tk()

root.title(
    "Carga Masiva API"
)

root.geometry(
    "1200x700"
)


# =========================================================
# FRAME LOGIN
# =========================================================

frame_login = tk.Frame(root)

frame_login.pack(
    pady=10
)

# USUARIO
tk.Label(
    frame_login,
    text="Usuario"
).grid(
    row=0,
    column=0
)

entry_usuario = tk.Entry(
    frame_login,
    width=20
)

entry_usuario.grid(
    row=0,
    column=1,
    padx=5
)

# PASSWORD
tk.Label(
    frame_login,
    text="Password"
).grid(
    row=0,
    column=2
)

entry_password = tk.Entry(
    frame_login,
    show="*",
    width=20
)

entry_password.grid(
    row=0,
    column=3,
    padx=5
)

# BOTÓN LOGIN
btn_login = tk.Button(
    frame_login,
    text="Login",
    command=login
)

btn_login.grid(
    row=0,
    column=4,
    padx=10
)


# =========================================================
# FRAME BOTONES
# =========================================================

frame_botones = tk.Frame(root)

frame_botones.pack(
    pady=10
)

# CARGAR EXCEL
btn_excel = tk.Button(
    frame_botones,
    text="Cargar Excel",
    command=cargar_excel
)

btn_excel.pack(
    side=tk.LEFT,
    padx=10
)

# ENVIAR
btn_enviar = tk.Button(
    frame_botones,
    text="Enviar API",
    command=enviar_datos
)

btn_enviar.pack(
    side=tk.LEFT,
    padx=10
)

# EXPORTAR
btn_exportar = tk.Button(
    frame_botones,
    text="Exportar Resultado",
    command=exportar_resultados
)

btn_exportar.pack(
    side=tk.LEFT,
    padx=10
)


# =========================================================
# TREEVIEW
# =========================================================

frame_tabla = tk.Frame(root)

frame_tabla.pack(
    fill=tk.BOTH,
    expand=True
)

# SCROLL
scroll_y = ttk.Scrollbar(
    frame_tabla
)

scroll_y.pack(
    side=tk.RIGHT,
    fill=tk.Y
)

scroll_x = ttk.Scrollbar(
    frame_tabla,
    orient="horizontal"
)

scroll_x.pack(
    side=tk.BOTTOM,
    fill=tk.X
)

# TABLA
tree = ttk.Treeview(
    frame_tabla,
    yscrollcommand=scroll_y.set,
    xscrollcommand=scroll_x.set
)

tree.pack(
    fill=tk.BOTH,
    expand=True
)

scroll_y.config(
    command=tree.yview
)

scroll_x.config(
    command=tree.xview
)


# =========================================================
# EJECUTAR APP
# =========================================================

root.mainloop()