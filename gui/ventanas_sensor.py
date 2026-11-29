"""Modo B (grabar y analizar) y Modo C (tiempo real)."""
from datetime import datetime

import numpy as np
import pandas as pd
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QHeaderView, QTableWidgetItem

from gui.comun import VentanaModo, crear_graficas, graficar
from src.config import BASE_DIR, DATA_LIVE_DIR, FS, SENSOR_COLS
from src.inference import (ClasificadorTiempoReal, frecuencia_efectiva, guardar_crudo,
                           nombre_sesion)


class VentanaSensor(VentanaModo):
    """Base de los modos que usan el sensor: conexión, frecuencia y gráficas."""

    def __init__(self, nombre, menu):
        super().__init__(nombre, menu)
        self.sensor = menu.sensor
        self.activo = False
        self.curvas = crear_graficas(self)
        self.btnConectar.clicked.connect(self._alternar_conexion)
        self.sensor.cambio.connect(self._cambio_sensor)
        self.sensor.muestra.connect(self.recibir)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refrescar)
        self.timer.start(50)

    def estado(self, texto: str):
        """Usa lblEstado si existe en el .ui; si no, la barra inferior de la ventana."""
        if hasattr(self, "lblEstado"):
            self.lblEstado.setText(texto)
        else:
            self.statusbar.showMessage(texto)

    def showEvent(self, event):
        super().showEvent(event)
        self._cambio_sensor()

    def _alternar_conexion(self):
        if self.sensor.stream:
            self.sensor.desconectar()
        else:
            self.sensor.conectar()

    def _cambio_sensor(self):
        if self.activo and not self.sensor.conectado:
            self.detener()  # conexión perdida
        self.lblEstadoSensor.setText(f"● {self.sensor.mensaje}")
        self.lblEstadoSensor.setStyleSheet(
            f"color: {'#2E7D5B' if self.sensor.conectado else '#55636E'};")
        self.btnConectar.setText("Desconectar" if self.sensor.stream else "Conectar sensor")
        self.btnConectar.setEnabled(self.sensor.escaner is None or self.sensor.stream is not None)
        if not self.sensor.conectado:
            self.lblFrecuencia.setText("— Hz")
        elif not self.activo:
            self.estado("Sensor listo.")
        self.actualizar_botones()

    def actualizar_botones(self):
        """Cada modo habilita aquí sus botones."""

    def refrescar(self):
        if not self.isVisible() or not self.sensor.conectado or len(self.sensor.vivo) < 2:
            return
        datos = np.array(self.sensor.vivo)
        hz = frecuencia_efectiva(datos[-FS * 3:, 0])
        aviso = " (revisar)" if len(datos) >= FS and abs(hz - FS) > 0.15 * FS else ""
        self.lblFrecuencia.setText(f"{hz:.0f} Hz{aviso}")
        if self.mostrar_vivo():
            # Bluetooth entrega muestras en ráfagas: se grafican con espaciado de 1/FS
            graficar(self.curvas, np.arange(len(datos)) / FS, datos[:, 1:])

    def mostrar_vivo(self) -> bool:
        return True

    def al_salir(self):
        if self.activo:
            self.detener()


class VentanaB(VentanaSensor):
    def __init__(self, menu):
        self.bloque = []
        super().__init__("modo_b", menu)
        self.btnIniciar.clicked.connect(self.iniciar)
        self.btnDetener.clicked.connect(self.detener)
        self.btnProcesar.clicked.connect(self.procesar)
        self.actualizar_botones()

    def iniciar(self):
        self.bloque = []
        self.sensor.vivo.clear()
        self.activo = True
        self.estado("● Grabando…")
        self.actualizar_botones()

    def recibir(self, muestra):
        if self.activo:
            self.bloque.append(muestra)

    def refrescar(self):
        super().refrescar()
        if self.activo and self.bloque:
            segundos = len(self.bloque) / FS
            self.estado(f"● Grabando: {len(self.bloque)} muestras ({segundos:.1f} s)")

    def mostrar_vivo(self):
        return self.activo or not self.bloque  # al detener se conserva la grabación

    def detener(self):
        self.activo = False
        if not self.bloque:
            self.estado("No se recibieron muestras.")
        else:
            datos = np.array(self.bloque)
            graficar(self.curvas, np.arange(len(datos)) / FS, datos[:, 1:])
            ruta = DATA_LIVE_DIR / nombre_sesion()
            try:
                guardar_crudo(self.bloque, ruta)
                self.estado(
                    f"{len(self.bloque)} muestras guardadas en {ruta.relative_to(BASE_DIR)}")
            except OSError as exc:
                self.error("No se pudo guardar", exc)
        self.actualizar_botones()

    def actualizar_botones(self):
        self.btnIniciar.setEnabled(self.sensor.conectado and not self.activo)
        self.btnDetener.setEnabled(self.activo)
        self.btnProcesar.setEnabled(bool(self.bloque) and not self.activo)

    def procesar(self):
        """Abre la ventana de resultados con el mismo pipeline del Modo A."""
        df = pd.DataFrame(np.array(self.bloque)[:, 1:], columns=SENSOR_COLS)
        ventana = self.menu.ventana("a")
        self.hide()
        ventana.show()
        ventana.analizar(df, f"grabacion_{datetime.now():%Y%m%d_%H%M%S}")


class VentanaC(VentanaSensor):
    def __init__(self, menu):
        self.clasificador = None
        super().__init__("modo_c", menu)
        self.btnIniciar.clicked.connect(self.iniciar)
        self.btnDetener.clicked.connect(self.detener)

    def iniciar(self):
        self.clasificador = ClasificadorTiempoReal(self.menu.modelo)
        self.sensor.vivo.clear()
        self.activo = True
        self.tblHistorial.clear()
        self.tblHistorial.setColumnCount(3)
        self.tblHistorial.setRowCount(0)
        self.tblHistorial.setHorizontalHeaderLabels(["Hora", "Clase", "Confianza"])
        self.tblHistorial.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.lblClaseActual.setText("Llenando ventana…")
        self.barConfianza.setValue(0)
        self.estado("● Clasificando en tiempo real")
        self.actualizar_botones()

    def actualizar_botones(self):
        self.btnIniciar.setEnabled(self.sensor.conectado and not self.activo)
        self.btnDetener.setEnabled(self.activo)

    def detener(self):
        self.activo = False
        self.clasificador = None
        self.estado("Detenido.")
        self.actualizar_botones()

    def recibir(self, muestra):
        if not self.activo:
            return
        try:
            salida = self.clasificador.agregar(muestra[1:])
        except Exception as exc:
            self.detener()
            self.error("Error en tiempo real", exc)
            return
        if salida:
            self.mostrar_prediccion(*salida)

    def mostrar_prediccion(self, clase, confianza):
        self.lblClaseActual.setText(clase.replace("_", " ").upper())
        sin_dato = np.isnan(confianza)
        self.barConfianza.setValue(0 if sin_dato else round(confianza * 100))
        texto = "—" if sin_dato else f"{confianza:.1%}"
        self.tblHistorial.insertRow(0)
        for j, valor in enumerate((datetime.now().strftime("%H:%M:%S"), clase, texto)):
            self.tblHistorial.setItem(0, j, QTableWidgetItem(valor))
        if self.tblHistorial.rowCount() > 50:
            self.tblHistorial.removeRow(50)
