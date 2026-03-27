#!/usr/bin/env python3
"""
Punto de entrada principal del editor JSON.
"""
from ui.main_window import JsonEditor

def main():
    app = JsonEditor()
    app.mainloop()

if __name__ == "__main__":
    main()