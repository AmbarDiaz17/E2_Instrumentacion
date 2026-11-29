import asyncio
import math
import struct
import time
from pathlib import Path
import pandas as pd
from bleak import BleakClient, BleakScanner
NOMBRE_SENSOR = "WTSensor1"
DIRECCION_SENSOR = "FA:81:12:D8:44:D0"
FRECUENCIA_HZ = 50
UUID_DATOS = "0000ffe4-0000-1000-8000-00805f9a34fb"
UUID_COMANDO = "0000ffe9-0000-1000-8000-00805f9a34fb"
MOVIMIENTOS = ["caminar", "brincar", "subir_escaleras"]
COLUMNAS = ["ax", "ay", "az", "gx", "gy", "gz"]
SUJETO = "S07"
DURACION_S = {"caminar": 45, "brincar": 30, "subir_escaleras": 30}
DESCARTAR_INICIO_S = 1
CARPETA_DATOS = Path(__file__).resolve().parent.parent / "data" / "raw"
CARPETA_DATOS.mkdir(parents=True, exist_ok=True)


def decodificar(datos: bytearray) -> list[list[float]]:
    """Convierte los bytes enviados por el sensor en mediciones [ax, ay, az, gx, gy, gz]."""
    mediciones = []
    i = 0
    while i + 20 <= len(datos):
        if datos[i] == 0x55 and datos[i + 1] == 0x61:
            ax, ay, az, gx, gy, gz = struct.unpack("<6h", datos[i + 2 : i + 14])
            acc = [v / 32768 * 16 for v in (ax, ay, az)]
            giro = [v / 32768 * 2000 for v in (gx, gy, gz)]
            mediciones.append(acc + giro)
            i += 20
        else:
            i += 1
    return mediciones


async def escanear_sensores(timeout: int = 8):
    """Lista los sensores WitMotion cercanos con su intensidad de señal (RSSI)."""
    print(f"Escaneando dispositivos Bluetooth durante {timeout} s...")
    encontrados = await BleakScanner.discover(timeout=timeout, return_adv=True)
    for direccion, (d, anuncio) in encontrados.items():
        if d.name and d.name.startswith("WT"):
            print(f"{direccion}   {d.name}   señal: {anuncio.rssi} dBm")


async def buscar_sensor():
    """Busca el sensor BLE por dirección MAC o por nombre."""
    print("Buscando el sensor...")
    if DIRECCION_SENSOR:
        sensor = await BleakScanner.find_device_by_address(DIRECCION_SENSOR, timeout=30)
    else:
        sensor = await BleakScanner.find_device_by_name(NOMBRE_SENSOR, timeout=30)
    if sensor:
        print(f"Sensor encontrado: {sensor.name}  ({sensor.address})")
    else:
        raise RuntimeError(
            f"No encontré '{DIRECCION_SENSOR or NOMBRE_SENSOR}'"
        )
    return sensor


async def leer_sensor(cliente: BleakClient, segundos: int, mostrar_cuenta: bool = False) -> pd.DataFrame:
    """Escucha notificaciones BLE hasta reunir `segundos * FRECUENCIA_HZ` muestras."""
    esperadas = segundos * FRECUENCIA_HZ
    limite_s = 2 * segundos + 5
    mediciones = []

    def al_recibir(_, datos):
        mediciones.extend(decodificar(datos))
    if not cliente.is_connected:
        await cliente.connect()
    await cliente.start_notify(UUID_DATOS, al_recibir)
    inicio = time.time()
    ultimo_mostrado = None
    try:
        while len(mediciones) < esperadas:
            if time.time() - inicio > limite_s:
                raise TimeoutError(
                    f"Solo llegaron {len(mediciones)} de {esperadas} muestras en {limite_s} s"
                )
            if mostrar_cuenta:
                restantes = math.ceil((esperadas - len(mediciones)) / FRECUENCIA_HZ)
                if restantes != ultimo_mostrado:
                    print(restantes, end=" ", flush=True)
                    ultimo_mostrado = restantes
            await asyncio.sleep(0.05)
    finally:
        if cliente.is_connected:
            await cliente.stop_notify(UUID_DATOS)
    return pd.DataFrame(mediciones[:esperadas], columns=COLUMNAS)
VARIANTES = {
    "caminar": [
        ("normal",   "Camina en línea recta a paso NORMAL"),
        ("rapido",   "Camina en línea recta a paso RÁPIDO"),
        ("lento",    "Camina en línea recta a paso LENTO"),
    ],
    "brincar": [
        ("bajo",     "Brinca en el lugar con saltos BAJOS"),
        ("alto",     "Brinca en el lugar con saltos ALTOS"),
        ("continuo", "Brinca en el lugar de forma CONTINUA, sin pausas"),
    ],
    "subir_escaleras": [
        ("normal",   "Sube un tramo de escaleras a paso NORMAL"),
        ("rapido",   "Sube un tramo de escaleras RÁPIDO"),
        ("lento",    "Sube un tramo de escaleras LENTO"),
    ],
}
REPETICIONES = 3
filas = []
for repeticion in range(1, REPETICIONES + 1):
    for movimiento, variantes in VARIANTES.items():
        for variante, instruccion in variantes:
            filas.append((movimiento, variante, repeticion, instruccion, DURACION_S[movimiento]))
PROTOCOLO = pd.DataFrame(
    filas,
    columns=["movimiento", "variante", "repeticion", "instruccion", "duracion_s"],
)
PROTOCOLO.index += 1


def mostrar_protocolo():
    """Imprime el resumen y la tabla completa de las 27 tomas."""
    total_s = (PROTOCOLO["duracion_s"] + DESCARTAR_INICIO_S).sum()
    print(f"{len(PROTOCOLO)} tomas por sujeto, unos {total_s / 60:.0f} min de grabación (sin contar las pausas)")
    print(PROTOCOLO[["movimiento", "variante", "repeticion", "duracion_s"]])


async def grabar_toma(cliente: BleakClient, numero: int):
    """Graba la toma `numero` del PROTOCOLO y la guarda en `data/`."""
    if numero not in PROTOCOLO.index:
        raise ValueError(f"Número de toma inválido: {numero}. Debe estar entre 1 y {len(PROTOCOLO)}.")
    toma = PROTOCOLO.loc[numero]
    segundos = int(toma.duracion_s) + DESCARTAR_INICIO_S
    print("=" * 70)
    print(f"  SUJETO {SUJETO}  -  TOMA {numero} de {len(PROTOCOLO)}  -  {toma.movimiento.upper()} ({toma.variante})")
    print(f"  {toma.instruccion}")
    print(f"  Duración: {toma.duracion_s} s")
    print("=" * 70)
    while True:
        input("Cuando estén listos (sensor ajustado en la cintura), presionen Enter...")
        if not cliente.is_connected:
            print("Reconectando...")
            await cliente.connect()
        for s in (3, 2, 1):
            print(f"{s}...", end=" ", flush=True)
            await asyncio.sleep(1)
        print("¡YA! Palmada y digan 'inicio'. Grabando:", end=" ", flush=True)
        try:
            df = await leer_sensor(cliente, segundos, mostrar_cuenta=True)
            break
        except TimeoutError as error:
            print(f"\n{error}. La toma no se guardó, repetir.\n")
    print("\n¡ALTO! Digan 'fin'.")
    df = df.iloc[DESCARTAR_INICIO_S * FRECUENCIA_HZ :].reset_index(drop=True)
    esperadas = int(toma.duracion_s) * FRECUENCIA_HZ
    assert len(df) == esperadas, f"Se esperaban {esperadas} muestras y hay {len(df)}"
    df["movimiento"] = toma.movimiento
    archivo = CARPETA_DATOS / f"{SUJETO}_{numero:02d}_{toma.movimiento}_{toma.variante}_r{toma.repeticion}.csv"
    df.to_csv(archivo, index=False)
    print(f"Guardado: {archivo}  ({len(df)} muestras)\n")


def tomas_pendientes() -> list[int]:
    """Devuelve los números de toma (1..27) del sujeto actual que aún no tienen CSV en `data/`."""
    pendientes = []
    for numero, toma in PROTOCOLO.iterrows():
        archivo = CARPETA_DATOS / f"{SUJETO}_{numero:02d}_{toma.movimiento}_{toma.variante}_r{toma.repeticion}.csv"
        if not archivo.exists():
            pendientes.append(numero)
    return pendientes


async def main():
    mostrar_protocolo()
    sensor = await buscar_sensor()
    async with BleakClient(sensor) as cliente:
        print("Conectado:", cliente.is_connected)
        # Desbloquear y fijar la tasa de salida del sensor a 50 Hz
        for comando in ("FFAA6988B5", "FFAA030800"):
            await cliente.write_gatt_char(UUID_COMANDO, bytes.fromhex(comando), response=False)
            await asyncio.sleep(0.2)
        while True:
            pendientes = tomas_pendientes()
            print(f"\nSujeto: {SUJETO} | Tomas completadas: {len(PROTOCOLO) - len(pendientes)}/{len(PROTOCOLO)}")
            if pendientes:
                print(f"Siguiente toma recomendada: {pendientes[0]}")
            entrada = input(
                f"Ingresa el número de toma a grabar (1-{len(PROTOCOLO)}), "
                "'todas' para grabar las pendientes en orden, o '0' para salir: "
            ).strip().lower()
            if entrada == "0":
                break
            elif entrada == "todas":
                for num in pendientes:
                    await grabar_toma(cliente, num)
            elif entrada.isdigit() and 1 <= int(entrada) <= len(PROTOCOLO):
                await grabar_toma(cliente, int(entrada))
            else:
                print("Entrada no válida, intenta de nuevo.")
if __name__ == "__main__":
    asyncio.run(main())
