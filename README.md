# Reconocimiento de actividades de la vida diaria con sensor inercial

Interfaz gráfica (PyQt6 + Qt Designer) que adquiere y clasifica tres actividades (**caminar**, **brincar** y **subir escaleras**) con un sensor **WitMotion WT9011DCL** colocado en la región lumbar.

| Modo | Función |
|---|---|
| **A** | Cargar un archivo `.csv` o `.mat` y procesarlo |
| **B** | Adquirir en vivo, detener, guardar y procesar |
| **C** | Clasificar en tiempo real con ventanas deslizantes |

## Vista general

![Pantalla de inicio](docs/capturas/inicio.png)


## Pipeline

1. **Protocolo:** 3 actividades × 3 variantes × 3 repeticiones = 27 tomas por sujeto, a 50 Hz.
2. **Preprocesado:** conversión numérica, eliminación de filas incompletas y descarte del primer segundo.
3. **Segmentación:** ventanas de 2 s (100 muestras) con 50 % de solape.
4. **Características:** 48 = 8 canales (6 ejes + magnitudes de aceleración y giro) × 6 estadísticos (media, desviación, mínimo, máximo, rango, RMS).
5. **Selección:** ANOVA (p < 0.05) y eliminación de redundancia (|r| ≥ 0.90), máximo 8.
6. **Modelos:** SVM RBF, Random Forest y MLP, evaluados con Leave-One-Subject-Out (con un solo sujeto se usa validación cruzada estratificada de 5 particiones). Se guarda el de mayor F1 macro.

## Estructura

```
├── main.py                 Abre la interfaz
├── requirements.txt        Librerias necesarias para la ejecución
├── gui/
│   ├── *.ui                Una ventana por archivo (editables en Qt Designer)
│   ├── imagenes/           Fondos y dibujo de colocación
│   ├── app.py              Inicio y menú principal
│   ├── fondo.py            Colocación de imágenes de fondo
│   ├── comun.py            Elementos compartidos
│   ├── sensor.py           Conexión al sensor
│   ├── ventana_a.py        Resultados de los modos A y B
│   └── ventanas_sensor.py  Adquisición (B) y tiempo real (C)
├── src/                    Configuración, pipeline, Bluetooth y entrenamiento previo
├── data/
│   ├── raw/                Grabaciones del protocolo
│   ├── test_samples/       Datos de prueba mínimos
│   └── live/               Grabaciones del Modo B (no se suben a Git)
├── models/                 har_pipeline.joblib
├── results/                Predicciones y métricas
└── docs/capturas/          Capturas de la interfaz
```

## Instalación desde cero

### 1. Requisitos
- Computadora con **Bluetooth Low Energy** (Windows 10/11, macOS o Linux). El Modo A no requiere sensor.
- Sensor WT9011DCL cargado (solo para grabar y para los modos B y C).
- [Python](https://www.python.org/downloads/) **3.13**. En Windows, marca **Add python.exe to PATH** al instalar.
- [Git](https://git-scm.com/downloads).

Comprueba en una terminal (PowerShell en Windows):
```bash
python --version
git --version
```

### 2. Descargar el proyecto
```bash
git clone https://github.com/<AmbarDiaz17>/<E2_Instrumentacion>.git
cd <E2_Instrumentacion>
```
Todos los comandos siguientes se ejecutan desde esta carpeta.

### 3. Crear y activar un entorno virtual

Windows (PowerShell):
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```
Si PowerShell bloquea la activación, ejecuta una vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` y repite.

### 4. Instalar dependencias
```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

| Librería | Uso |
|---|---|
| PyQt6, pyqtgraph | Interfaz y gráficas en vivo |
| bleak | Bluetooth Low Energy |
| numpy, pandas, scipy | Señales y archivos `.mat` |
| scikit-learn, joblib | Modelos |
| matplotlib, seaborn | Figuras de resultados |

### 5. Permisos de Bluetooth
- Activa Bluetooth. No hace falta emparejar el sensor, al menos para Windows.

Cierra la app de WitMotion u otro programa conectado al sensor: solo admite una conexión.

## Inicio rápido

El modelo entrenado está en `models/har_pipeline.joblib`. La interfaz usa siempre ese archivo. Comprueba que carga y abre la aplicación:
```bash
python -m src.revisar_modelo
python main.py
```
En el Modo A, abre un archivo de `data/test_samples/`, el repositorio ya tiene un par de archivos para prueba, en las demás es necesario usar el sensor.

## Reentrenar desde cero o usar otros modelos

En `src/*.py` se encuentra todo lo necesario para repetir el procedimiento experimental que nos generó el modelo Random Forest entrenado, el cual se enceuntra en `models/har_pipeline.joblib`, sin embargo, este archivo se puede remplazar por otro modelo de machine learning, usando para entrenamiento los datos de `data/raw` o adquiriendo otros desde cero. Antes de probarlo, haz antes una copia de `models/har_pipeline.joblib`. La interfaz no depende del modelo.


### Guía de uso rápido.

1. Grabar datos
En `src/acquisition.py` cambia `SUJETO` (S01, S02, …) y `DIRECCION_SENSOR` por la dirección de tu sensor. Si la dejas como `""`, se busca por `NOMBRE_SENSOR`, que debe coincidir con el nombre Bluetooth de tu equipo. La interfaz se conecta a la dirección `DEFAULT_SENSOR_ADDRESS` de `src/config.py` o, si no aparece, al primer dispositivo cuyo nombre empiece con `WT`.

```bash
python -m src.acquisition
```
Coloca el sensor en la cintura (L3–L5) siempre con la misma orientación. Cada toma se guarda en `data/raw/` como `S01_01_caminar_normal_r1.csv`.

2. Entrenar y evaluar
```bash
python -m src.train_evaluate
```
Genera `models/har_pipeline.joblib`, las métricas en `results/*.csv` y las figuras en `results/figuras_articulo/`. Se necesitan las tres actividades; para LOSO, al menos dos sujetos.

3. Crear datos de prueba
```bash
python -m src.make_test_samples S01
```
Crea un `.csv` y un `.mat` por actividad en `data/test_samples/`. Si provienen de un sujeto usado para entrenar, sirven para comprobar la instalación.

4. Probar un archivo sin interfaz
```bash
python -m src.train_evaluate --predict data/test_samples/prueba_caminar.csv
```

## Formato de los datos

Columnas obligatorias (sin distinguir mayúsculas): `ax, ay, az` en g y `gx, gy, gz` en °/s, muestreadas a 50 Hz. La columna `movimiento` (`caminar`, `brincar`, `subir_escaleras`) es opcional y permite calcular métricas. En `.mat`, cada columna es un vector con ese nombre, o bien una matriz N×6 en ese orden. Se requieren al menos 100 muestras para una clasificación.

## Guía de uso de la interfaz

El primer segundo de las señales de los modos A y B se descarta (si son suficientemente largas), igual que en el entrenamiento. **← Menú** regresa al menú principal.

### 1. Inicio y menú
Al ejecutar `python main.py` aparece la pantalla de bienvenida. Presiona **Comenzar** para abrir el menú.

![Menú principal](docs/capturas/menu.png)

*Menú principal.*

### 2. Colocación del sensor
Léela antes de grabar: parte baja de la espalda (L3–L5), firme y con la misma orientación del entrenamiento, de forma vertical con el botón visible, como se observa en la imagen guía.

![Guía de colocación del sensor](docs/capturas/guia.png)

*Guía de colocación del sensor.*

### 3. Modo A · Analizar un archivo
1. Presiona **Abrir archivo y analizar** y elige un `.csv` o `.mat` (el repositorio ya tiene algunos archivos prueba).
2. Revisa las señales, la actividad predominante y la predicción de cada ventana.
3. Abre las tablas con **Ver características** y **Ver métricas**. Las métricas requieren la columna `movimiento`.

Las predicciones se guardan automáticamente en `results/`.

![Modo A: señales y predicciones de un archivo](docs/capturas/modo_a.png)

*Modo A: señales y predicciones de un archivo.*

![Tabla de características; ★ indica las que usa el modelo](docs/capturas/caracteristicas.png)

*Tabla de características; ★ indica las que usa el modelo.*

![Métricas por clase y matriz de confusión](docs/capturas/metricas.png)

*Métricas por clase y matriz de confusión.*

### 4. Modo B · Grabar y analizar
1. Conecta el sensor (se busca automáticamente) y verifica que marque cerca de **50 Hz**.
2. Presiona **Iniciar grabación**, realiza la actividad durante al menos 3 s y presiona **Detener**. Los datos crudos se guardan en `data/live/`.
3. Presiona **Analizar grabación** para abrir los resultados, procesados con el mismo pipeline del Modo A, pero en su propia ventana.

![Modo B: adquisición desde el sensor](docs/capturas/modo_b.png)

*Modo B: adquisición desde el sensor.*

![Modo B: resultados de la grabación](docs/capturas/modo_b_resultados.png)

*Modo B: resultados de la grabación.*

### 5. Modo C · Tiempo real
1. Conecta el sensor (la conexión se comparte con el Modo B).
2. Presiona **Iniciar clasificación**. La primera predicción aparece a los 2 s y se actualiza cada segundo, con confianza e historial.
3. Presiona **Detener**.

El nivel de confianza es la probabilidad que el modelo asigna a la clase mostrada; no garantiza que sea correcta. El modelo siempre elige una de las tres actividades, incluso en reposo.

![Modo C: clase predicha y nivel de confianza](docs/capturas/modo_c.png)

*Modo C: clase predicha y nivel de confianza.*

## Editar la interfaz e imágenes
```bash
pip install PySide6
pyside6-designer gui/menu.ui
```
- **Fondos:** `gui/imagenes/fondo_inicio.png` y `gui/imagenes/fondo_menu.png` (cuadrados).
- **Cambiar el dibujo:** reemplaza `gui/imagenes/colocacion.png` conservando el nombre (proporción 560×500).
- **Colores:** propiedad `styleSheet` de la ventana principal de cada `.ui`.
- No cambies los `objectName` existentes ni los nombres de los *layouts* de las gráficas.

## Solución de problemas

| Problema | Solución |
|---|---|
| `No module named ...` | Activa el entorno virtual y ejecuta `pip install -r requirements.txt` desde la carpeta del proyecto. |
| No aparece el sensor | Enciéndelo, acércalo, cierra otras apps y vuelve a buscar. |
| Frecuencia marcada con (revisar) | Desconecta y vuelve a conectar. La app envía el comando de 50 Hz al conectar. |
| «No se pudo cargar el modelo» | Copia el modelo como `models/har_pipeline.joblib` y ejecuta `python -m src.revisar_modelo`. |
| Error o aviso al cargar el modelo | Instala la versión de scikit-learn con la que se entrenó. |
| «Señal demasiado corta» | El archivo debe tener al menos 2 s (100 muestras). |
| Predicciones poco fiables | Revisa colocación y orientación del sensor, y que los datos sean a 50 Hz. |

## Referencia del sensor
[Protocolo Bluetooth 5.0 de WitMotion](https://wit-motion.gitbook.io/witmotion-sdk/ble-5.0-protocol/bluetooth-5.0-communication-protocol)
