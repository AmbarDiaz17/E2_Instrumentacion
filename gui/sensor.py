"""Conexión única al sensor"""
from collections import deque

from PyQt6.QtCore import QObject, pyqtSignal

from src.config import DEFAULT_SENSOR_ADDRESS, FS
from src.sensor_ble import BLEScannerWorker, BLEStreamWorker

SEGUNDOS_VISIBLES = 15


def elegir_sensor(dispositivos: list) -> str | None:
    """Prefiere la dirección configurada; si no está, el primer dispositivo «WT…»."""
    for _, direccion in dispositivos:
        if direccion.upper() == DEFAULT_SENSOR_ADDRESS.upper():
            return direccion
    return next((d for n, d in dispositivos if n.lower().startswith("wt")), None)


class Sensor(QObject):
    muestra = pyqtSignal(tuple)      # (t, ax, ay, az, gx, gy, gz)
    cambio = pyqtSignal()            # cambió el estado de la conexión

    def __init__(self):
        super().__init__()
        self.escaner = None
        self.stream = None
        self.conectado = False
        self.mensaje = "Desconectado"
        self.vivo = deque(maxlen=FS * SEGUNDOS_VISIBLES)

    @property
    def ocupado(self) -> bool:
        return self.escaner is not None or self.stream is not None

    def conectar(self):
        if self.ocupado:
            return
        self.escaner = BLEScannerWorker(timeout=6.0, parent=self)
        self.escaner.devices_found.connect(self._encontrados)
        self.escaner.scan_error.connect(self._error_busqueda)
        self.escaner.finished.connect(self._busqueda_terminada)
        self._informar("Buscando sensor…")
        self.escaner.start()

    def _encontrados(self, dispositivos):
        direccion = elegir_sensor(dispositivos)
        if direccion is None:
            self._informar("No se encontró el sensor. Enciéndelo y acércalo.")
            return
        self.vivo.clear()
        self.stream = BLEStreamWorker(direccion, parent=self)
        self.stream.sample_received.connect(self._recibir)
        self.stream.status_changed.connect(self._estado)
        self.stream.finished.connect(self._stream_terminado)
        self.stream.start()
        self._informar("Conectando…")

    def _error_busqueda(self, mensaje):
        self._informar(mensaje)

    def _busqueda_terminada(self):
        self.escaner = None
        self.cambio.emit()

    def _recibir(self, muestra):
        self.vivo.append(muestra)
        self.muestra.emit(muestra)

    def _estado(self, mensaje, conectado):
        self.conectado = conectado
        self._informar(mensaje)

    def _stream_terminado(self):
        # Conserva el mensaje de error, si lo hubo
        self.stream = None
        if self.conectado:
            self.mensaje = "Desconectado"
        self.conectado = False
        self.cambio.emit()

    def _informar(self, mensaje):
        self.mensaje = mensaje
        self.cambio.emit()

    def desconectar(self):
        if self.stream:
            self.stream.stop()

    def cerrar(self):
        self.desconectar()
        if self.stream:
            self.stream.wait(12000)
        if self.escaner:
            self.escaner.wait(8000)
