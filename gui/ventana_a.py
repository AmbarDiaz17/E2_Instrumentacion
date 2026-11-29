"""Resultados del pipeline: Modo A (archivo) y grabaciones del Modo B."""
from pathlib import Path

import numpy as np
from PyQt6.QtWidgets import QFileDialog

from gui.comun import Ventana, VentanaModo, crear_graficas, graficar, llenar_tabla
from src.config import CLASES, DATA_TEST_DIR, FS, RESULTS_DIR, SENSOR_COLS
from src.inference import calcular_metricas, procesar_senal
from src.processing import FEATURE_NAMES, cargar_archivo


class VentanaResultados(VentanaModo):
    """Ejecuta el pipeline y muestra los resultados (base de los modos A y B)."""

    def __init__(self, nombre, menu):
        super().__init__(nombre, menu)
        self.resultados = None
        self.ventana_caract = None
        self.ventana_metricas = None
        self.curvas = crear_graficas(self)
        self.btnCaracteristicas.clicked.connect(self.ver_caracteristicas)

    def analizar(self, df, origen: str):
        """Pipeline completo. Guarda los resultados en results/ automáticamente."""
        self._limpiar()
        self.lblArchivo.setText(f"{origen}  ·  {len(df)} muestras  ·  {len(df) / FS:.1f} s")
        graficar(self.curvas, np.arange(len(df)) / FS, df[SENSOR_COLS].to_numpy(float))
        try:
            res = procesar_senal(self.menu.modelo, df)
        except Exception as exc:
            self.error("No se pudo analizar", exc)
            return
        self.resultados = res
        conteo = res["prediccion"].value_counts()
        detalle = ", ".join(f"{c}: {n}" for c, n in conteo.items())
        self.lblResumen.setText(
            f"Actividad predominante: {conteo.index[0].replace('_', ' ').upper()}   "
            f"({len(res)} ventanas · {detalle})")

        filas = []
        for n, r in enumerate(res.to_dict("records"), start=1):
            confianza = "—" if np.isnan(r["confianza"]) else f"{r['confianza']:.1%}"
            filas.append((n, f"{r['muestra_inicio'] / FS:.1f}", f"{r['muestra_fin'] / FS:.1f}",
                          r.get("movimiento", "—"), r["prediccion"], confianza))
        llenar_tabla(self.tblPredicciones,
                     ["Ventana", "Inicio (s)", "Fin (s)", "Real", "Predicha", "Confianza"], filas)

        self.btnCaracteristicas.setEnabled(True)
        self.mostrar_metricas(res)

        try:
            RESULTS_DIR.mkdir(parents=True, exist_ok=True)
            salida = RESULTS_DIR / f"predicciones_{Path(origen).stem}.csv"
            res.to_csv(salida, index=False)
            self.statusbar.showMessage(f"Resultados guardados en results/{salida.name}", 8000)
        except OSError as exc:
            self.error("No se pudieron guardar los resultados", exc)

    def mostrar_metricas(self, res):
        """Solo el Modo A muestra métricas: las grabaciones no tienen etiquetas."""

    def _limpiar(self):
        self.resultados = None
        self._cerrar_secundarias()
        self.tblPredicciones.setRowCount(0)
        self.lblResumen.setText("Sin resultados todavía.")
        self.btnCaracteristicas.setEnabled(False)

    def ver_caracteristicas(self):
        usadas = list(self.menu.modelo["selected_features"])
        orden = usadas + [f for f in FEATURE_NAMES if f not in usadas]
        datos = self.resultados[["muestra_inicio", "muestra_fin", *orden]]
        encabezados = ["muestra_inicio", "muestra_fin",
                       *[f"★ {f}" if f in usadas else f for f in orden]]
        self.ventana_caract = Ventana("caracteristicas", self)
        llenar_tabla(self.ventana_caract.tblCaracteristicas, encabezados,
                     list(datos.itertuples(index=False, name=None)))
        self.ventana_caract.show()

    def _cerrar_secundarias(self):
        for v in (self.ventana_caract, self.ventana_metricas):
            if v:
                v.close()

    def al_salir(self):
        self._cerrar_secundarias()


class VentanaA(VentanaResultados):
    def __init__(self, menu):
        super().__init__("modo_a", menu)
        self.btnAbrirArchivo.clicked.connect(self.abrir_archivo)
        self.btnMetricas.clicked.connect(self.ver_metricas)

    def abrir_archivo(self):
        ruta, _ = QFileDialog.getOpenFileName(
            self, "Abrir datos crudos", str(DATA_TEST_DIR), "Datos (*.csv *.mat)")
        if not ruta:
            return
        try:
            df = cargar_archivo(ruta)
        except Exception as exc:
            self.error("Archivo no válido", exc)
            return
        self.analizar(df, Path(ruta).name)

    def mostrar_metricas(self, res):
        m = calcular_metricas(res)
        if m:
            self.lblMetricas.setText(
                f"Exactitud: {m['exactitud']:.2%}   |   Precisión macro: {m['precision']:.3f}"
                f"   |   Sensibilidad macro: {m['recall']:.3f}   |   F1 macro: {m['f1']:.3f}")
        else:
            self.lblMetricas.setText("Sin etiquetas reales: no se calculan métricas.")
        self.btnMetricas.setEnabled(m is not None)

    def _limpiar(self):
        super()._limpiar()
        self.lblMetricas.setText("")
        self.btnMetricas.setEnabled(False)

    def ver_metricas(self):
        m = calcular_metricas(self.resultados)
        self.ventana_metricas = Ventana("metricas", self)
        v = self.ventana_metricas
        kappa = "no aplica (una sola clase real)" if m["kappa"] is None else f"{m['kappa']:.3f}"
        v.lblMetricas.setText(
            f"Ventanas: {m['ventanas']}   |   Exactitud: {m['exactitud']:.2%}   |   "
            f"Kappa: {kappa}")
        llenar_tabla(v.tblPorClase, ["Clase", "Precisión", "Sensibilidad", "F1", "Soporte"],
                     m["por_clase"])
        llenar_tabla(v.tblConfusion, ["Real \\ Predicha", *CLASES],
                     [(c, *fila) for c, fila in zip(CLASES, m["confusion"])])
        v.show()


class VentanaResultadosB(VentanaResultados):
    """Resultados de una grabación, con el título del Modo B."""

    def __init__(self, menu):
        super().__init__("modo_b_resultados", menu)
