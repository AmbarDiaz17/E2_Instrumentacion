# Reconocimiento de actividades de la vida diaria con sensor inercial

Interfaz gráfica (PyQt6 + Qt Designer) que adquiere y clasifica tres actividades (**caminar**, **brincar** y **subir escaleras**) con un sensor **WitMotion WT9011DCL** colocado en la cintura.

| Modo | Función |
|---|---|
| **A** | Cargar un archivo `.csv` o `.mat` y procesarlo |
| **B** | Adquirir en vivo, detener, guardar y procesar |
| **C** | Clasificar en tiempo real con ventanas deslizantes |

## Pipeline

1. **Protocolo:** 3 actividades × 3 variantes × 3 repeticiones = 27 tomas por sujeto, a 50 Hz.
2. **Preprocesado:** conversión numérica, eliminación de filas incompletas y descarte del primer segundo.
3. **Segmentación:** ventanas de 2 s (100 muestras) con 50 % de solape.
4. **Características:** 48 = 8 canales (6 ejes + magnitudes de aceleración y giro) × 6 estadísticos (media, desviación, mínimo, máximo, rango, RMS).
5. **Selección:** ANOVA (p < 0.05) y eliminación de redundancia (|r| ≥ 0.90), máximo 8.
6. **Modelos:** SVM RBF, Random Forest y MLP, evaluados con Leave-One-Subject-Out (con un solo sujeto se usa validación cruzada estratificada de 6 particiones). Se guarda el de mayor F1 macro.

## Estructura

```
├── main.py                 Abre la interfaz
├── requirements.txt
├── gui/
│   ├── *.ui                Una ventana por archivo
│   ├── imagenes/           Dibujos de la interfaz
│   ├── app.py              Menú principal
│   ├── comun.py            Elementos compartidos
│   ├── sensor.py           Conexión al sensor
│   ├── ventana_a.py        Modo A
│   └── ventanas_sensor.py  Modos B y C
├── src/                    Configuración, pipeline, Bluetooth y entrenamiento
├── data/
│   ├── raw/                Grabaciones del protocolo
│   ├── test_samples/       Datos de prueba mínimos
│   └── live/               Grabaciones del Modo B (no se suben a Git)
├── models/                 har_pipeline.joblib 
├── results/                Predicciones y métricas
└── docs/capturas/          Capturas dentro de la interfaz
```

## Instalación desde cero

### 1. Requisitos
- Computadora con **Bluetooth Low Energy**. El Modo A no requiere sensor.
- Sensor WT9011DCL cargado (solo para grabar y para los modos B y C).
- [Python](https://www.python.org/downloads/) **3.10 a 3.12**.
- [Git](https://git-scm.com/downloads).

Comprueba en una terminal (PowerShell en Windows):
```bash
python --version
git --version
```
En macOS/Linux puede que el comando sea `python3`.

### 2. Descargar el proyecto
```bash
git clone https://github.com/<AmbarDiaz17>/<E2_Instrumentacion>.git
cd <E3_Instrumentacion>
```
Todos los comandos siguientes se ejecutan desde esta carpeta.

### 3. Crear y activar un entorno virtual

Windows (PowerShell):
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```
Si PowerShell bloquea la activación, ejecuta una vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` y repite.

macOS / Linux:
```bash
python3 -m venv .venv
source .venv/bin/activate
```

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
- **Windows:** activa Bluetooth. No hace falta emparejar el sensor.
- **macOS:** permite Bluetooth a la terminal o editor en *Ajustes del Sistema → Privacidad y seguridad → Bluetooth*.
- **Linux:** el servicio `bluetooth` (BlueZ) debe estar activo.

Recuerda que el sensor solo admite una conección, deberás cerrar la app de WitMotion u otro programa conectado al sensor.

## Inicio rápido

El modelo entrenado está en `models/har_pipeline.joblib`. La interfaz usa siempre ese archivo. Comprueba que carga y abre la aplicación:
```bash
python -m src.revisar_modelo
python main.py
```
En el Modo A, abre un archivo de `data/test_samples/` o puedes usar los de `data/raw/`.

### 1. Grabar datos
En `src/acquisition.py` cambia `SUJETO` (S01, S02, …) y `DIRECCION_SENSOR` por la dirección de tu sensor. Si la dejas como `""`, se busca por `NOMBRE_SENSOR`, que debe coincidir con el nombre Bluetooth de tu equipo. La interfaz se conecta a la dirección `DEFAULT_SENSOR_ADDRESS` de `src/config.py` o, si no aparece, al primer dispositivo cuyo nombre empiece con `WT`.

```bash
python -m src.acquisition
```
Coloca el sensor en la región lumbar (L3–L5) siempre con la misma orientación, de forma vertical con el botón visible. Cada toma se guarda en `data/raw/` como `S01_01_caminar_normal_r1.csv`.

### 2. Entrenar y evaluar
```bash
python -m src.train_evaluate
```
Genera `models/har_pipeline.joblib`, las métricas en `results/*.csv` y las figuras en `results/figuras_articulo/`. Se necesitan las tres actividades; para LOSO, al menos dos sujetos diferentes.

### 3. Crear datos de prueba
```bash
python -m src.make_test_samples S01
```
Crea un `.csv` y un `.mat` por actividad en `data/test_samples/`. Si provienen de un sujeto usado para entrenar, sirven para comprobar la instalación, **no** para estimar el desempeño.

### Probar un archivo sin interfaz
```bash
python -m src.train_evaluate --predict data/test_samples/prueba_caminar.csv
```

## Formato de los datos

Columnas obligatorias (sin distinguir mayúsculas): `ax, ay, az` en g y `gx, gy, gz` en °/s, muestreadas a 50 Hz. La columna `movimiento` (`caminar`, `brincar`, `subir_escaleras`) es opcional y permite calcular métricas. En `.mat`, cada columna es un vector con ese nombre, o bien una matriz N×6 en ese orden. Se requieren al menos 100 muestras, es decir, una ventana.

## Guía de uso

El menú principal abre cada función en su propia ventana; **← Menú** regresa. El primer segundo de cada señal se descarta siempre (si es suficientemente larga), igual que en el entrenamiento.

![Menú](docs/capturas/menu.png)

### Colocación del sensor
Léela antes de grabar en el modo B o C: parte baja de la espalda (L3–L5), firme y con la misma orientación del entrenamiento.

![Guía](docs/capturas/guia.png)

### Modo A · Analizar un archivo
1. **Abrir archivo y analizar** y elige un `.csv` o `.mat`.
2. Revisa señales, actividad predominante, gráfica de datos crudos y etiquetas por ventana.
3. Con **Ver características** y **Ver métricas** se abren las tablas. Las métricas requieren la columna `movimiento`.

Las predicciones se guardan automáticamente en `results/`.

![Modo A](docs/capturas/modo_a.png)

### Modo B · Grabar y analizar
1. **Conectar sensor** (se busca automáticamente) y verifica que marque cerca de **50 Hz**.
2. **Iniciar grabación**, realiza la actividad (mínimo 3 s) y **Detener**. Los datos crudos se guardan en `data/live/`.
3. **Analizar grabación** abre los resultados con el mismo pipeline del Modo A.

![Modo B](docs/capturas/modo_b.png)

### Modo C · Tiempo real
1. **Conectar sensor** (se busca automáticamente) y verifica que marque cerca de **50 Hz**.
2. **Iniciar clasificación**. La primera predicción aparece a los 2 s y se actualiza cada segundo, con confianza e historial.
3. **Detener**.

El nivel de confianza es la probabilidad que el modelo asigna a la clase mostrada; no garantiza que sea correcta ya que el modelo siempre elige una de las tres actividades, incluso en reposo.

![Modo C](docs/capturas/modo_c.png)

## Capturas de pantalla
En cada ventana presiona **F12** (o **Fn + F12**). Se guardan en `docs/capturas/` con los nombres que usa este README.

## Editar la interfaz

Puedes realizar cualquier modificación que te sea conveniente como: los colores, las imágenes o el texto desde QTdesigner, pero NO cambies los `objectName` existentes ni los nombres de los *layouts* de las gráficas.

## Solución de problemas

| Problema | Solución |
|---|---|
| `No module named ...` | Activa el entorno virtual y ejecuta `pip install -r requirements.txt` desde la carpeta del proyecto. |
| No aparece el sensor | Enciéndelo, acércalo, cierra otras apps y vuelve a buscar. |
| Frecuencia con ⚠ | Desconecta y vuelve a conectar. La app envía el comando de 50 Hz al conectar. |
| «Señal demasiado corta» | Graba al menos 3 s. |
| Predicciones poco fiables | Revisa colocación y orientación del sensor, y que los datos sean a 50 Hz. |
| «No se pudo cargar el modelo»* | Copia el modelo como `models/har_pipeline.joblib` y ejecuta `python -m src.revisar_modelo`. |
| Error o aviso al cargar el modelo* | Instala la versión de scikit-learn con la que se entrenó. |

Estos últimos dos problemas (*) solo en caso de que desees entrenar otro modelo y remplazar el que utiliza (Random Forest con 8 características no colineales) por algún otro modelo.

## Referencia del sensor
[Protocolo Bluetooth 5.0 de WitMotion](https://wit-motion.gitbook.io/witmotion-sdk/ble-5.0-protocol/bluetooth-5.0-communication-protocol)
