"""Configuración de la interfaz."""
import customtkinter as ctk

# Configuración global de UI
ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")

# Configuración de ventanas
DEFAULT_WINDOW_WIDTH = 1020
DEFAULT_WINDOW_HEIGHT = 700
MIN_WINDOW_WIDTH = 900
MIN_WINDOW_HEIGHT = 560

# Colores para tags
TAG_COLORS = {
    "dup": {"background": "#fff59d"},
    "cum_warn": {"foreground": "#e65100"},
    "cum_missing": {"foreground": "#b71c1c"}
}

# Configuración de botones de filtro
BAD_CUM_BUTTON = {
    "active": {"fg": "#c62828", "hover": "#b71c1c"},
    "warning": {"fg": "#e65100", "hover": "#bf360c"},
    "inactive": {"fg": "gray40", "hover": "gray30"}
}