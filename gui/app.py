"""Inicio y menú principal. El diseño de cada ventana está en su archivo .ui."""
import sys

from PyQt6.QtWidgets import QApplication

from gui.comun import Ventana, VentanaModo
from gui.fondo import poner_fondo
from gui.sensor import Sensor
from gui.ventana_a import VentanaA, VentanaResultadosB
from gui.ventanas_sensor import VentanaB, VentanaC
from src.inference import cargar_modelo

VENTANAS = {"guia": lambda menu: VentanaModo("guia", menu),
            "a": VentanaA, "b": VentanaB, "resultados_b": VentanaResultadosB, "c": VentanaC}


class Menu(Ventana):
    def __init__(self):
        super().__init__("menu")
        poner_fondo(self, "fondo_menu.png")
        self.sensor = Sensor()
        self.abiertas = {}
        self.modelo = None
        for boton, clave in ((self.btnGuia, "guia"), (self.btnModoA, "a"),
                             (self.btnModoB, "b"), (self.btnModoC, "c")):
            boton.clicked.connect(lambda _, c=clave: self.abrir(c))
        self._cargar_modelo()

    def _cargar_modelo(self):
        try:
            self.modelo = cargar_modelo()
        except Exception as exc:
            self.error("No se pudo cargar el modelo", exc)
        for boton in (self.btnModoA, self.btnModoB, self.btnModoC):
            boton.setEnabled(self.modelo is not None)

    def ventana(self, clave):
        if clave not in self.abiertas:
            self.abiertas[clave] = VENTANAS[clave](self)
        return self.abiertas[clave]

    def abrir(self, clave):
        ventana = self.ventana(clave)
        self.hide()
        ventana.show()

    def closeEvent(self, event):
        self.sensor.cerrar()
        event.accept()
        QApplication.quit()


class Inicio(Ventana):

    def __init__(self, menu: Menu):
        super().__init__("inicio")
        self.menu = menu
        poner_fondo(self, "fondo_inicio.png")
        self.btnComenzar.clicked.connect(self.comenzar)

    def comenzar(self):
        self.menu.show()
        self.hide()

    def closeEvent(self, event):
        self.menu.close()  # cerrar la bienvenida termina la aplicación
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setQuitOnLastWindowClosed(False)
    menu = Menu()
    inicio = Inicio(menu)
    inicio.show()
    sys.exit(app.exec())
