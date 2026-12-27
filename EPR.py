import sys
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QFrame, QLabel,
    QVBoxLayout, QHBoxLayout, QPushButton, QStackedWidget,
    QTableWidget, QTableWidgetItem, QLineEdit, QHeaderView
)
from PySide6.QtCore import Qt


# ===================== CARD PREMIUM =====================
class ModernCard(QFrame):
    def __init__(self, title, value, subtitle=""):
        super().__init__()
        self.setObjectName("modernCard")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)

        self.title = QLabel(title)
        self.title.setObjectName("cardTitle")

        self.value = QLabel(value)
        self.value.setObjectName("cardValue")

        self.subtitle = QLabel(subtitle)
        self.subtitle.setObjectName("cardSub")

        layout.addWidget(self.title)
        layout.addWidget(self.value)
        layout.addWidget(self.subtitle)
        layout.addStretch()


# ===================== DASHBOARD =====================
class DashboardPanel(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setSpacing(25)

        title = QLabel("Dashboard Ejecutivo")
        title.setObjectName("panelTitle")
        layout.addWidget(title)

        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(20)

        cards_layout.addWidget(ModernCard("Ingresos", "$ 245.000.000", "+12% este mes"))
        cards_layout.addWidget(ModernCard("Usuarios", "5.340", "+320 nuevos"))
        cards_layout.addWidget(ModernCard("Pedidos", "1.240", "87 pendientes"))
        cards_layout.addWidget(ModernCard("Satisfacción", "94%", "Excelente"))

        layout.addLayout(cards_layout)
        layout.addStretch()


# ===================== CLIENTES =====================
class ClientesPanel(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setSpacing(15)

        header_layout = QHBoxLayout()

        title = QLabel("Gestión de Clientes")
        title.setObjectName("panelTitle")

        search = QLineEdit()
        search.setPlaceholderText("🔍 Buscar cliente...")
        search.setObjectName("searchBox")
        search.setFixedWidth(250)

        header_layout.addWidget(title)
        header_layout.addStretch()
        header_layout.addWidget(search)

        layout.addLayout(header_layout)

        table = QTableWidget(6, 3)
        table.setHorizontalHeaderLabels(["Nombre", "Email", "Estado"])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setObjectName("modernTable")
        table.setAlternatingRowColors(True)
        table.verticalHeader().setVisible(False)

        data = [
            ("Juan Pérez", "juan@email.com", "Activo"),
            ("María Gómez", "maria@email.com", "Activo"),
            ("Carlos Ruiz", "carlos@email.com", "Inactivo"),
            ("Ana Torres", "ana@email.com", "Activo"),
            ("Luis Martínez", "luis@email.com", "Pendiente"),
            ("Sofía López", "sofia@email.com", "Activo"),
        ]

        for row, row_data in enumerate(data):
            for col, value in enumerate(row_data):
                item = QTableWidgetItem(value)

                if col == 2:
                    if value == "Activo":
                        item.setForeground(Qt.green)
                    elif value == "Inactivo":
                        item.setForeground(Qt.red)
                    else:
                        item.setForeground(Qt.darkYellow)

                table.setItem(row, col, item)

        layout.addWidget(table)


# ===================== FACTURACIÓN =====================
class FacturasPanel(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)

        title = QLabel("Facturación")
        title.setObjectName("panelTitle")
        layout.addWidget(title)

        layout.addWidget(ModernCard("Facturas Emitidas", "890", "Últimos 30 días"))
        layout.addWidget(ModernCard("Facturas Pendientes", "120", "Requieren seguimiento"))

        layout.addStretch()


# ===================== CONFIGURACIÓN =====================
class ConfigPanel(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)

        title = QLabel("Configuración del Sistema")
        title.setObjectName("panelTitle")

        layout.addWidget(title)
        layout.addWidget(ModernCard("Modo Oscuro", "Desactivado"))
        layout.addWidget(ModernCard("Versión Sistema", "v2.4.1"))
        layout.addStretch()


# ===================== MAIN WINDOW =====================
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ERP Empresarial Premium")
        self.resize(1350, 750)

        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)

        # -------- Sidebar --------
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(260)

        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(25, 30, 25, 25)
        sidebar_layout.setSpacing(10)

        logo = QLabel("🚀 CORPORATE ERP")
        logo.setObjectName("logo")
        sidebar_layout.addWidget(logo)

        self.stack = QStackedWidget()
        self.menu_buttons = []

        modules = {
            "🏠 Dashboard": DashboardPanel(),
            "👥 Clientes": ClientesPanel(),
            "🧾 Facturación": FacturasPanel(),
            "⚙ Configuración": ConfigPanel()
        }

        for name, widget in modules.items():
            btn = QPushButton(name)
            btn.setCheckable(True)
            btn.setObjectName("menuButton")
            btn.setCursor(Qt.PointingHandCursor)

            sidebar_layout.addWidget(btn)
            self.menu_buttons.append(btn)

            self.stack.addWidget(widget)
            btn.clicked.connect(lambda checked, w=widget, b=btn: self.switch_panel(w, b))

        self.menu_buttons[0].setChecked(True)

        sidebar_layout.addStretch()

        main_layout.addWidget(sidebar)
        main_layout.addWidget(self.stack)

        # -------- ESTILOS PREMIUM --------
        self.setStyleSheet("""
        QMainWindow {
            background-color: #f8fafc;
        }

        #sidebar {
            background-color: #0f172a;
        }

        #logo {
            color: white;
            font-size: 18px;
            font-weight: bold;
            margin-bottom: 20px;
        }

        #menuButton {
            background-color: transparent;
            color: #cbd5e1;
            padding: 12px;
            border-radius: 10px;
            text-align: left;
            font-size: 14px;
        }

        #menuButton:hover {
            background-color: #1e293b;
            color: white;
        }

        #menuButton:checked {
            background-color: #1e293b;
            color: white;
            border-left: 4px solid #6366f1;
            padding-left: 8px;
        }

        #panelTitle {
            font-size: 26px;
            font-weight: 600;
            color: #0f172a;
        }

        #modernCard {
            background-color: white;
            border-radius: 16px;
            border: 1px solid #e2e8f0;
        }

        #modernCard:hover {
            border: 1px solid #6366f1;
        }

        #cardTitle {
            font-size: 13px;
            color: #64748b;
        }

        #cardValue {
            font-size: 24px;
            font-weight: bold;
            color: #0f172a;
        }

        #cardSub {
            font-size: 12px;
            color: #94a3b8;
        }

        #searchBox {
            padding: 8px;
            border-radius: 8px;
            border: 1px solid #cbd5e1;
        }

        #modernTable {
            background-color: white;
            border-radius: 14px;
            border: 1px solid #e2e8f0;
            gridline-color: #f1f5f9;
        }

        QHeaderView::section {
            background-color: #f1f5f9;
            border: none;
            padding: 8px;
            font-weight: 600;
        }

        QTableWidget::item:selected {
            background-color: #6366f1;
            color: white;
        }
        """)

    def switch_panel(self, widget, button):
        self.stack.setCurrentWidget(widget)
        for btn in self.menu_buttons:
            btn.setChecked(False)
        button.setChecked(True)


# ===================== RUN =====================
if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())