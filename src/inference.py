
from collections import deque
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import (accuracy_score, cohen_kappa_score, confusion_matrix,
                             precision_recall_fscore_support)

try:
    from src.config import CLASES, DISCARD_INITIAL_SAMPLES, FS, MODEL_PATH, SENSOR_COLS
    from src.processing import FEATURE_NAMES, extraer_caracteristicas_ventana, procesar_dataframe
except ImportError:
    from config import CLASES, DISCARD_INITIAL_SAMPLES, FS, MODEL_PATH, SENSOR_COLS
    from processing import FEATURE_NAMES, extraer_caracteristicas_ventana, procesar_dataframe

CLAVES_MODELO = ("model", "scaler", "selected_features", "window_size", "step_size")


def cargar_modelo(ruta: str | Path = MODEL_PATH) -> dict:
    """Carga el artefacto generado por train_evaluate.py."""
    ruta = Path(ruta)
    if not ruta.exists():
        raise FileNotFoundError(
            f"No existe el modelo. Cópialo en {ruta}"
        )
    artefacto = joblib.load(ruta)
    if not isinstance(artefacto, dict) or any(k not in artefacto for k in CLAVES_MODELO):
        raise ValueError(f"El .joblib debe ser un diccionario con las claves {CLAVES_MODELO}")
    if artefacto.get("fs", FS) != FS:
        raise ValueError(f"El modelo es de {artefacto['fs']} Hz y la aplicación usa {FS} Hz")
    return artefacto


def clasificar(artefacto: dict, df_features: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Selección de atributos -> escalado -> clasificación. Devuelve (clases, confianza)."""
    X = artefacto["scaler"].transform(df_features[artefacto["selected_features"]])
    modelo = artefacto["model"]
    preds = modelo.predict(X)
    if not hasattr(modelo, "predict_proba"):
        return preds, np.full(len(preds), np.nan)
    proba = modelo.predict_proba(X)
    columna = {c: i for i, c in enumerate(modelo.classes_)}
    # Probabilidad asignada a la clase que se reporta
    confianza = np.array([proba[i, columna[p]] for i, p in enumerate(preds)])
    return preds, confianza


def procesar_senal(artefacto: dict, df: pd.DataFrame, descartar_inicio: bool = True,
                   etiqueta_real: str | None = None) -> pd.DataFrame:
    """Pipeline completo sobre una señal cruda. Devuelve una fila por ventana."""
    if etiqueta_real:
        df = df.assign(movimiento=etiqueta_real)
    res = procesar_dataframe(
        df,
        window_size=artefacto["window_size"],
        step_size=artefacto["step_size"],
        discard_initial=DISCARD_INITIAL_SAMPLES if descartar_inicio else 0,
    )
    # Los índices se reportan respecto a la señal original
    if descartar_inicio and len(df) > DISCARD_INITIAL_SAMPLES + artefacto["window_size"]:
        res["muestra_inicio"] += DISCARD_INITIAL_SAMPLES
        res["muestra_fin"] += DISCARD_INITIAL_SAMPLES
    preds, confianza = clasificar(artefacto, res)
    res["prediccion"] = preds
    res["confianza"] = confianza
    return res


def calcular_metricas(res: pd.DataFrame) -> dict | None:
    """Métricas básicas si hay etiquetas reales reconocidas; en caso contrario, no las obtiene"""
    if "movimiento" not in res.columns:
        return None
    validas = res[res["movimiento"].isin(CLASES)]
    if validas.empty:
        return None
    y, yp = validas["movimiento"].to_numpy(), validas["prediccion"].to_numpy()
    # Promedios macro solo sobre las clases presentes (reales o predichas)
    presentes = [c for c in CLASES if c in y or c in yp]
    prec, rec, f1, soporte = precision_recall_fscore_support(
        y, yp, labels=CLASES, average=None, zero_division=0)
    macro = precision_recall_fscore_support(
        y, yp, labels=presentes, average="macro", zero_division=0)
    kappa = cohen_kappa_score(y, yp) if len(np.unique(y)) > 1 else None
    return {
        "ventanas": len(validas),
        "exactitud": accuracy_score(y, yp),
        "precision": macro[0],
        "recall": macro[1],
        "f1": macro[2],
        "kappa": kappa,
        "por_clase": list(zip(CLASES, prec, rec, f1, soporte)),
        "confusion": confusion_matrix(y, yp, labels=CLASES),
    }


class ClasificadorTiempoReal:
    """Ventana deslizante para el Modo C: entrega una predicción cada `step_size` muestras."""

    def __init__(self, artefacto: dict):
        self.artefacto = artefacto
        self.buffer = deque(maxlen=artefacto["window_size"])
        self.nuevas = 0

    def agregar(self, muestra) -> tuple[str, float] | None:
        self.buffer.append(muestra)
        self.nuevas += 1
        if len(self.buffer) < self.buffer.maxlen or self.nuevas < self.artefacto["step_size"]:
            return None
        self.nuevas = 0
        feats = extraer_caracteristicas_ventana(np.asarray(self.buffer, dtype=np.float64))
        preds, conf = clasificar(self.artefacto, pd.DataFrame([feats], columns=FEATURE_NAMES))
        return str(preds[0]), float(conf[0])


def guardar_crudo(muestras: list, ruta: str | Path, etiqueta: str | None = None) -> pd.DataFrame:
    """Guarda muestras (t, ax, ay, az, gx, gy, gz) en .csv o .mat."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(muestras, columns=["tiempo_s", *SENSOR_COLS])
    if etiqueta:
        df["movimiento"] = etiqueta
    if ruta.suffix.lower() == ".mat":
        from scipy.io import savemat
        savemat(ruta, {c: df[c].to_numpy(dtype=object if c == "movimiento" else float) for c in df})
    else:
        df.to_csv(ruta, index=False)
    return df


def nombre_sesion() -> str:
    marca = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"sesion_{marca}.csv"


def frecuencia_efectiva(tiempos) -> float:
    """Frecuencia de muestreo medida a partir de las marcas de tiempo de llegada."""
    if len(tiempos) < 2 or tiempos[-1] <= tiempos[0]:
        return 0.0
    return (len(tiempos) - 1) / (tiempos[-1] - tiempos[0])
