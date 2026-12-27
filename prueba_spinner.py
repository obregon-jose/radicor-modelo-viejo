from PySide6.QtWidgets import QApplication, QPushButton, QWidget, QVBoxLayout
from PySide6.QtCore import QThread, Signal, QSize
from PySide6.QtGui import QMovie, QIcon
import time

# Hilo de trabajo para no bloquear la UI
class Worker(QThread):
    finished = Signal()

    def run(self):
        # Simula una tarea que tarda 5 segundos
        time.sleep(5)
        self.finished.emit()


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Botón con Spinner integrado")
        
        layout = QVBoxLayout()
        self.button = QPushButton("Iniciar acción")
        layout.addWidget(self.button)
        self.setLayout(layout)

        # Conectar el click del botón
        self.button.clicked.connect(self.start_action)

        # Preparar spinner como QMovie
        self.movie = QMovie("loading.gif")  # tu GIF de spinner
        self.movie.setScaledSize(QSize(48, 48))  # tamaño del spinner
        self.movie.frameChanged.connect(self.update_icon)

    def update_icon(self):
        # Actualiza el icono del botón en cada frame del GIF
        pixmap = self.movie.currentPixmap()
        self.button.setIcon(QIcon(pixmap))

    def start_action(self):
        # Cambiar estado del botón y arrancar spinner
        self.button.setEnabled(False)
        self.button.setText("")  # quitar texto
        self.movie.start()       # iniciar animación

        # Ejecutar la tarea en segundo plano
        self.worker = Worker()
        self.worker.finished.connect(self.task_finished)
        self.worker.start()

    def task_finished(self):
        # Cuando termina la tarea, restaurar botón
        self.movie.stop()
        self.button.setIcon(QIcon())  # quitar icono
        self.button.setText("Iniciar acción")
        self.button.setEnabled(True)


if __name__ == "__main__":
    app = QApplication([])
    window = MainWindow()
    window.show()
    app.exec()