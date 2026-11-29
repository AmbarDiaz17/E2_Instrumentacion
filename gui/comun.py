"""Elementos compartidos por todas las ventanas."""
from pathlib import Path

import numpy as np
import pyqtgraph as pg
from PyQt6 import uic
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import QHeaderView, QMainWindow, QMessageBox, QTableWidgetItem

from src.config import BASE_DIR

GUI_DIR = Path(__file__).parent
CAPTURAS_DIR = BASE_DIR / "docs" / "capturas"
COLORES_EJES = ("#FF841F", "#89FF2F", "#52A1E7")


class Ventana(QMainWindow):

    def __init__(self, nombre: str, parent=None):
        super().__init__(parent)
        self.nombre = nombre
        uic.loadUi(str(GUI_DIR / f"{nombre}.ui"), self)
        QShortcut(QKeySequence("F12"), self).activated.connect(self.capturar_pantalla)

    def error(self, titulo, detalle):
        QMessageBox.warning(self, titulo, str(detalle))

    def capturar_pantalla(self):
        CAPTURAS_DIR.mkdir(parents=True, exist_ok=True)
        if self.grab().save(str(CAPTURAS_DIR / f"{self.nombre}.png")):
            self.statusbar.showMessage(f"Captura guardada: docs/capturas/{self.nombre}.png", 6000)


class VentanaModo(Ventana):

    def __init__(self, nombre: str, menu):
        super().__init__(nombre)
        self.menu = menu
        self.btnVolver.clicked.connect(self.close)

    def al_salir(self):
        """Cada modo detiene aquí lo que tenga en marcha."""

    def closeEvent(self, event):
        self.al_salir()
        self.menu.show()
        event.accept()


def crear_graficas(ventana) -> dict:
    """Inserta las gráficas de acelerómetro y giroscopio en los contenedores del .ui."""
    curvas = {}
    for tipo, titulo, unidad in (("Acc", "Acelerómetro", "g"), ("Gyro", "Giroscopio", "°/s")):
        grafica = pg.PlotWidget(background="#FFFFFF")
        grafica.setTitle(titulo, color="#1B1F23")
        grafica.setLabel("left", unidad)
        grafica.setLabel("bottom", "Tiempo", units="s")
        grafica.showGrid(x=True, y=True, alpha=0.2)
        grafica.addLegend(offset=(10, 5))
        getattr(ventana, f"layout_plot{tipo}").addWidget(grafica)
        curvas[tipo] = [grafica.plot(name=eje, pen=pg.mkPen(color, width=1.5))
                        for eje, color in zip("XYZ", COLORES_EJES)]
    return curvas


def graficar(curvas: dict, t, datos):
    for i in range(3):
        curvas["Acc"][i].setData(t, datos[:, i])
        curvas["Gyro"][i].setData(t, datos[:, i + 3])


def llenar_tabla(tabla, columnas, filas):
    tabla.clear()
    tabla.setColumnCount(len(columnas))
    tabla.setRowCount(len(filas))
    tabla.setHorizontalHeaderLabels(columnas)
    for i, fila in enumerate(filas):
        for j, valor in enumerate(fila):
            if isinstance(valor, (float, np.floating)):
                texto = "—" if np.isnan(valor) else f"{valor:.4f}"
            else:
                texto = str(valor)
            tabla.setItem(i, j, QTableWidgetItem(texto))
    tabla.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
