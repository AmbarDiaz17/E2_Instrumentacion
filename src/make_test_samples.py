"""Copia una toma real de cada clase de data/raw a data/test_samples (.csv y .mat).

Uso:  python -m src.make_test_samples [SUJETO]      (ejemplo: S01)
"""
import sys

from scipy.io import savemat

try:
    from src.config import CLASES, DATA_RAW_DIR, DATA_TEST_DIR, SENSOR_COLS
    from src.processing import cargar_archivo
except ImportError:
    from config import CLASES, DATA_RAW_DIR, DATA_TEST_DIR, SENSOR_COLS
    from processing import cargar_archivo


def main() -> None:
    sujeto = sys.argv[1] if len(sys.argv) > 1 else ""
    DATA_TEST_DIR.mkdir(parents=True, exist_ok=True)
    for clase in CLASES:
        archivos = sorted(DATA_RAW_DIR.glob(f"{sujeto}*{clase}*.csv"))
        if not archivos:
            print(f"Sin archivos para '{clase}' en {DATA_RAW_DIR}")
            continue
        df = cargar_archivo(archivos[0])
        base = DATA_TEST_DIR / f"prueba_{clase}"
        df.to_csv(base.with_suffix(".csv"), index=False)
        datos = {c: df[c].to_numpy() for c in SENSOR_COLS}
        if "movimiento" in df.columns:
            datos["movimiento"] = df["movimiento"].to_numpy(dtype=object)
        savemat(base.with_suffix(".mat"), datos)
        print(f"{archivos[0].name} -> {base.name}.csv / .mat")


if __name__ == "__main__":
    main()
