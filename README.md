# Trabajo Práctico Integrador – Entregable 1 (Unidades 1, 2 y 3)
**Cátedra:** Infraestructura para Ciencia de Datos – Licenciatura en Ciencia de Datos (UTN FRLP)  
**Grupo:** Grupo 2 – *Turnos y tiempos de espera*  
**Integrantes:** Lautaro Ferreyra - Martín Guillermo Gerbaldo

---

## 1. Descripción del proyecto y origen de los datos
Este proyecto resuelve el análisis de demanda y tiempos de espera por especialidad en un centro de atención ambulatoria utilizando **Python/Pandas** y **Jupyter Notebook**.

### Origen y generación del dataset (`datos/turnos.csv`)
El archivo `datos/turnos.csv` fue generado sintéticamente mediante un script reproducible en Python (`pandas` y `numpy`, con semilla fija `seed=42`). Simula la actividad de **350 turnos ficticios** distribuidos entre septiembre y octubre de 2026 a través de 8 especialidades médicas (*clínica*, *pediatría*, *odontología*, *cardiología*, *traumatología*, *dermatología*, *oftalmología* y *ginecología*).

Para demostrar el flujo de validación y limpieza, se incorporaron intencionalmente **10 registros con valores faltantes o inconsistencias** (dentro del rango de 5 a 15 exigido por la consigna), detallados en la sección de decisiones de limpieza.

---

## 2. Parte A – Unidad 1: Fundamentos de infraestructura

### 2.1. Flujo de datos y esquema de procesamiento
El procesamiento sigue una arquitectura de **ingesta batch local**:

1. **Almacenamiento (Entrada):** El archivo `datos/turnos.csv` reside en el disco del equipo anfitrión (*host*) y se expone al entorno de ejecución en modo solo lectura mediante un *bind mount* (`./datos:/app/datos:ro`).
2. **Carga y Procesamiento en Memoria:** Al ejecutarse el proceso en Python, el archivo CSV se lee desde el disco hacia la memoria RAM como un `DataFrame` de Pandas, donde se normalizan las cadenas de texto, se filtran/imputan las anomalías y se calculan las agregaciones por especialidad y estado.
3. **Persistencia (Salida):** Los resultados generados (`resumen_especialidades.csv` y `datos_procesados.parquet`) se escriben en `/app/resultados`, directorio mapeado mediante otro *bind mount* (`./resultados:/app/resultados`) hacia el disco local para garantizar su persistencia.

```text
[Disco Host: ./datos/turnos.csv]
        │
        ▼  (Lectura I/O)
┌───────────────────────────────────────────────────────────┐
│  Entorno de Ejecución (Python + Pandas + PyArrow)         │
│                                                           │
│  [Almacenamiento] ──► [RAM: DataFrame] ──► [CPU: Cálculo] │
│                             │                             │
│                             ▼                             │
│                    [Serialización Salida]                 │
└───────────────────────────────────────────────────────────┘
        │
        ▼  (Escritura I/O)
[Disco Host: ./resultados/resumen_especialidades.csv & .parquet]
```

### 2.2. Función de los recursos de hardware
* **CPU (Procesador):** Ejecuta las instrucciones del intérprete de Python, el parseo de texto del CSV, las operaciones vectorizadas de filtrado y agrupación (`groupby`) en Pandas, y los algoritmos de compresión (Snappy) al serializar el archivo Parquet.
* **RAM (Memoria Principal):** Almacena en memoria volátil el entorno de ejecución, las librerías cargadas y la estructura completa del `DataFrame` durante toda el procesamiento, ya que Pandas opera *in-memory*.
* **Almacenamiento (Disco):** Provee persistencia no volátil para el código fuente, el entorno de ejecución, el archivo CSV de entrada y los archivos de salida generados (`resumen_especialidades.csv` y `datos_procesados.parquet`).
* **Red:** Interviene únicamente en la fase inicial de instalación de dependencias (`requirements.txt`) desde los repositorios de PyPI. Durante la ejecución del análisis sobre los datos locales, la red no participa en el flujo.

### 2.3. Configuración local recomendada y justificación
Para ejecutar este flujo de trabajo de manera fluida en un equipo local de desarrollo y análisis, se propone la siguiente configuración:
* **CPU:** Procesador de 4 núcleos físicos / 8 hilos (ej. Intel Core i5 / AMD Ryzen 5). *Justificación:* Aunque Pandas ejecuta la mayoría de sus operaciones en un solo hilo, disponer de múltiples núcleos evita bloqueos del sistema operativo mientras corren simultáneamente Jupyter Notebook, el motor de contenedores y el navegador web.
* **RAM:** 16 GB DDR4/DDR5. *Justificación:* El sistema operativo, el entorno de contenedores y Jupyter consumen de base entre 4 y 6 GB. Contar con 16 GB deja margen holgado para manipular datasets tabulares en memoria sin recurrir a paginación en disco (*swap*).
* **Almacenamiento:** Unidad SSD NVMe de 256 GB o superior. *Justificación:* Acelera drásticamente la carga de entornos, el inicio de Jupyter y las operaciones de lectura/escritura frente a un disco rígido mecánico (HDD).

### 2.4. Escalamiento a 3 millones de registros y cuello de botella
Si el dataset creciera de 300 a **3.000.000 de registros** (un incremento de $10.000\times$, pasando de ~15 KB a ~150-200 MB en disco):
* **Principal cuello de botella:** La **memoria RAM** (seguida por el procesamiento mono-hilo de **CPU** durante el parseo de texto).
* **Qué se observaría primero y por qué:** Al cargar un CSV de ~200 MB en Pandas, la representación interna de cadenas de texto (*strings* como objetos de Python) y las copias intermedias generadas durante las transformaciones multiplican el consumo entre **3 y 5 veces** el tamaño en disco (pudiendo superar 1 GB solo para ese proceso). Si la memoria disponible es insuficiente, se observaría una caída abrupta del rendimiento por uso intensivo de *swap* o la terminación abrupta del proceso por falta de memoria (**OOMKilled**). En segundo lugar, se observaría un pico sostenido al 100% en un único núcleo de CPU durante el parseo secuencial del texto (`pd.read_csv`).

### 2.5. Comparación: Ejecución Local vs. Nube
| Criterio | Ejecución Local (PC) | Ejecución en la Nube (VM / Cloud Batch) |
| :--- | :--- | :--- |
| **Costo** | Nulo (amortizado en hardware propio). | Pago por uso (cómputo, almacenamiento y transferencia). |
| **Escalabilidad** | Limitada al hardware físico disponible en el equipo. | Elástica; permite asignar decenas de GB de RAM o múltiples vCPUs bajo demanda. |
| **Privacidad y control** | Total; los datos nunca salen del disco local. | Requiere gestión de permisos (IAM), cifrado y cumplimiento normativo. |
| **Colaboración / Automatización** | Depende de que la PC esté encendida y configurada. | Centralizada; fácil integración con disparadores programados (*cron* / pipelines). |
| **Conclusión para el escenario** | **Óptima** para 350 registros y análisis exploratorio. | Innecesaria para este volumen, pero recomendada si el volumen escalara a millones de turnos diarios. |

---

## 3. Parte B – Unidad 2: Python, Pandas y Jupyter

### 3.1. Exploración inicial (`notebooks/analisis.ipynb`)
En el notebook exploratorio se carga `datos/turnos.csv` con `pd.read_csv()` y se inspeccionan sus dimensiones (`350 filas × 6 columnas`), tipos de datos (`info()`) y estadísticas descriptivas (`describe(include="all")`), verificando la distribución de fechas, estados y tiempos de espera antes de aplicar transformaciones.

### 3.2. Decisiones de limpieza de datos
Sobre los 350 registros originales se detectaron **10 anomalías**, aplicándose los siguientes criterios determinísticos:
1. **Normalización de texto (`especialidad` y `estado`):** Se aplicó `.str.strip().str.lower()` para unificar variantes tipográficas como `"  Clínica "` (`TRN-0103`) a `"clínica"` y `"ATENDIDO"` (`TRN-0316`) a `"atendido"`.
2. **Nulos en `especialidad` (2 registros: `TRN-0045`, `TRN-0191`):** Se imputaron con el valor `"sin_especificar"` para conservar la trazabilidad del volumen total de turnos sin mezclarlos con especialidades médicas válidas.
3. **Nulo en `hora_programada` (1 registro: `TRN-0131`):** Se conservó el registro imputando `"no_informada"`, dado que la hora programada no afecta el cálculo de promedios de espera ni los conteos por especialidad.
4. **Valores negativos en `minutos_espera` (2 registros: `TRN-0068` con `-5` y `TRN-0276` con `-12`):** Dado que el diccionario de datos del escenario define el dominio estricto de `minutos_espera` como **entero no negativo** (`>= 0`) —contabilizando `0` cuando el paciente es llamado a horario o con antelación—, todo valor negativo constituye una **inconsistencia de dominio / error de carga**. Se invalidaron convirtiéndolos a `NaN` para evitar que distorsionen a la baja el promedio de espera (alternativamente, si se quisiera reflejar atención anticipada sin romper el dominio, podría truncarse a `0` mediante `.clip(lower=0)`).
5. **Nulos en `minutos_espera` (3 registros originales + 2 invalidados = 5 en total):**
   * En turnos con estado `cancelado` o `ausente` (`TRN-0013`, `TRN-0276`), se imputó `0` minutos ya que el paciente no fue atendido.
   * En turnos con estado `atendido` (`TRN-0086`, `TRN-0211`, `TRN-0068`), se mantuvieron como `NaN` para que se contabilicen dentro de la cantidad de turnos atendidos pero **no sesguen** el promedio de espera (Pandas ignora `NaN` por defecto en `.mean()`).

### 3.3. Resultados del análisis (`resultados/resumen_especialidades.csv`)
A partir del dataset limpio, se calcularon la cantidad de turnos por especialidad y estado, el promedio de minutos de espera sobre los turnos efectivamente atendidos y la identificación de aquellas especialidades que superan los **20 minutos** de espera promedio (*traumatología*, *clínica*, *pediatría* y *oftalmología*):

| especialidad | total_turnos | turnos_atendidos | turnos_ausentes | turnos_cancelados | espera_promedio_min | supera_20_min |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| traumatología | 32 | 25 | 6 | 1 | 28.72 | True |
| clínica | 99 | 63 | 16 | 20 | 26.73 | True |
| pediatría | 53 | 39 | 8 | 6 | 24.95 | True |
| oftalmología | 25 | 18 | 4 | 3 | 20.56 | True |
| cardiología | 38 | 30 | 5 | 3 | 17.27 | False |
| ginecología | 30 | 17 | 9 | 4 | 16.71 | False |
| odontología | 45 | 29 | 10 | 6 | 13.32 | False |
| dermatología | 26 | 20 | 4 | 2 | 11.21 | False |
| sin_especificar | 2 | 2 | 0 | 0 | 8.50 | False |

### 3.4. Exportación a Parquet y comparación con CSV
El conjunto de datos procesado se exporta en formato columnar Apache Parquet en **`resultados/datos_procesados.parquet`** mediante `df.to_parquet("resultados/datos_procesados.parquet", index=False)` y se compara contra un archivo CSV equivalente con exactamente los mismos datos limpios:

| Característica | Archivo CSV equivalente | Archivo Parquet (`resultados/datos_procesados.parquet`) |
| :--- | :--- | :--- |
| **Tamaño medido (350 filas)** | 18.074 bytes | 7.781 bytes *(56,95% más liviano)* |
| **Organización física** | Orientado a filas (*row-oriented*), texto plano UTF-8. | Orientado a columnas (*column-oriented*), formato binario comprimido (Snappy). |
| **Esquema y tipos de datos** | No almacena metadatos de tipos; requiere inferencia en cada lectura. | Embebe el esquema (*schema*) con los tipos exactos (`int64`, `string`, `bool`). |
| **Rendimiento analítico** | Obliga a leer y parsear todas las columnas completas. | Permite *projection pushdown* (leer únicamente las columnas solicitadas en la consulta). |

## 4. Parte C – Unidad 3: Docker, Dockerfile y Compose

### 4.1. Configuración y ejecución del procesamiento

Se creó el script no interactivo `src/procesar.py`, que lee `datos/turnos.csv`, aplica las reglas de limpieza de la Unidad 2, genera el resumen por especialidad y exporta los datos procesados a CSV y Parquet en `resultados/`.

El archivo `requirements.txt` declara las dependencias `pandas==2.2.3` y `pyarrow==18.1.0`. El `Dockerfile` utiliza `python:3.11-slim`, instala esas dependencias y copia `src/` a la imagen. El archivo `.dockerignore` evita enviar archivos innecesarios durante la construcción.

En `compose.yaml` se configuró el servicio `procesamiento`, utilizando los bind mounts `./datos:/app/datos:ro` y `./resultados:/app/resultados` para mantener el CSV de entrada y los resultados en el host.

Para ejecutar el proyecto desde una copia limpia, se requiere Docker con Docker Compose en funcionamiento; no es necesario instalar Python, Pandas o PyArrow en el host. Con Git instalado, se puede clonar el repositorio y situarse en su directorio:

```bash
git clone https://github.com/lauferreyra/infraestructura-tp-grupo2.git
cd infraestructura-tp-grupo2
```

```bash
docker compose config
docker compose up --build
```

Para consultar el estado y los mensajes del servicio:

```bash
docker compose ps -a
docker compose logs procesamiento
```

Los resultados pueden consultarse desde el host:

```bash
ls -lh resultados/
```

### 4.2. Verificación del procesamiento con Docker Compose

Se ejecutó el procesamiento mediante `docker compose up --build`, utilizando un contenedor basado en Python 3.11 con Pandas y PyArrow.

El procesamiento leyó correctamente 350 registros del archivo `datos/turnos.csv` y generó los siguientes archivos en el directorio `resultados/` del equipo anfitrión:

| Archivo | Tamaño |
|---|---:|
| `datos_procesados.csv` | 18.074 bytes |
| `datos_procesados.parquet` | 7.781 bytes |
| `resumen_especialidades.csv` | Generado correctamente |

El archivo Parquet ocupa aproximadamente un 56,95 % menos espacio que el CSV equivalente, utilizando compresión Snappy.

Los resultados permiten identificar cuatro especialidades con esperas promedio superiores a 20 minutos: traumatología, clínica, pediatría y oftalmología.

La ejecución del script informó que el procesamiento finalizó correctamente.

**Verificación de reproducibilidad:** se clonó el repositorio de GitHub en un directorio independiente y se ejecutó `docker compose up --build`. El procesamiento finalizó correctamente, generando los archivos CSV y Parquet en el directorio `resultados/`, sin necesidad de instalar Python, Pandas ni PyArrow directamente en el equipo anfitrión.

### 4.3. Prueba de persistencia y regeneración de resultados

**Objetivo:** comprobar que los archivos generados por el procesamiento persisten en el equipo anfitrión (*host*) después de eliminar el contenedor Docker, y que pueden regenerarse correctamente mediante Docker Compose.

Esta prueba permite verificar que el almacenamiento de los resultados es independiente del ciclo de vida del contenedor, gracias a la utilización de bind mounts.

#### 4.3.1. Ejecución inicial del procesamiento

Se construyó la imagen Docker y se ejecutó el servicio de procesamiento mediante el siguiente comando:

```bash
docker compose up --build
```

Este comando construye la imagen a partir del `Dockerfile` y ejecuta el script `src/procesar.py` dentro del contenedor.

El procesamiento lee los 350 registros del dataset `datos/turnos.csv` y genera los siguientes archivos:

- `resultados/resumen_especialidades.csv`
- `resultados/datos_procesados.csv`
- `resultados/datos_procesados.parquet`

Para verificar su existencia en el host se utilizó:

```bash
ls -lh resultados/
```

#### 4.3.2. Cálculo de hashes SHA-256

Antes de eliminar el contenedor, se calcularon los hashes SHA-256 del resumen y del archivo Parquet:

```bash
shasum -a 256 resultados/resumen_especialidades.csv resultados/datos_procesados.parquet
```

Posteriormente, se guardaron los valores obtenidos en un archivo auxiliar para poder realizar una comparación automática:

```bash
shasum -a 256 resultados/resumen_especialidades.csv resultados/datos_procesados.parquet > hashes_antes.txt
```

El hash SHA-256 permite comprobar la integridad de los archivos. Si dos archivos tienen exactamente el mismo contenido, sus hashes coinciden.

#### 4.3.3. Eliminación del contenedor

Se detuvo y eliminó el contenedor administrado por Docker Compose:

```bash
docker compose down
```

Para comprobar su eliminación se consultó el estado de los servicios:

```bash
docker compose ps -a
```

El comando `docker compose down` elimina los contenedores y las redes creados por Compose, pero no elimina los archivos almacenados en los directorios del host vinculados mediante bind mounts.

#### 4.3.4. Verificación de persistencia

Una vez eliminado el contenedor, se comprobó nuevamente la existencia de los archivos:

```bash
ls -lh resultados/
```

Para verificar que el resumen CSV y el archivo Parquet conservaran su contenido original, se compararon sus hashes:

```bash
shasum -a 256 -c hashes_antes.txt
```

**Resultado esperado:**

```text
resultados/resumen_especialidades.csv: OK
resultados/datos_procesados.parquet: OK
```

Este resultado demuestra que ambos archivos permanecen disponibles en el host y que su contenido no fue modificado al eliminar el contenedor.

#### 4.3.5. Recreación del contenedor

Posteriormente, se volvió a crear el contenedor y se ejecutó nuevamente el procesamiento:

```bash
docker compose up --build --force-recreate
```

La opción `--force-recreate` obliga a Docker Compose a recrear el contenedor, incluso si su configuración o imagen no cambiaron.

Se comprobó el estado final mediante:

```bash
docker compose ps -a
```

**Resultado esperado:** el servicio `procesamiento` debe finalizar con estado `Exited (0)`, que indica una ejecución exitosa.

Para consultar los mensajes de ejecución se utilizó:

```bash
docker compose logs procesamiento
```

También se volvieron a comparar los hashes:

```bash
shasum -a 256 -c hashes_antes.txt
```

La coincidencia de los hashes confirma que los archivos regenerados son idénticos a los originales a nivel de bytes. Si el Parquet difiere por metadatos de serialización, es necesario comparar los datos almacenados para verificar su equivalencia lógica.

#### 4.3.6. Regeneración de archivos desde cero

Para comprobar que el sistema es capaz de generar nuevamente los resultados, se eliminaron únicamente los tres archivos derivados del procesamiento:

```bash
rm resultados/resumen_especialidades.csv \
   resultados/datos_procesados.csv \
   resultados/datos_procesados.parquet
```

No se eliminó ni modificó el archivo original `datos/turnos.csv`.

A continuación, se ejecutó nuevamente el servicio:

```bash
docker compose run --rm procesamiento
```

Este comando crea un nuevo contenedor temporal del servicio `procesamiento`, ejecuta el script y elimina automáticamente dicho contenedor al finalizar.

Finalmente, se verificó la regeneración de los archivos:

```bash
ls -lh resultados/
```

**Resultado esperado:** los tres archivos CSV y Parquet deben aparecer nuevamente dentro del directorio `resultados/` del host.

#### 4.3.7. Resultados de las verificaciones

| Verificación | Resultado |
|---|---|
| Generación inicial de CSV y Parquet | Correcta |
| Persistencia del resumen CSV después de eliminar el contenedor | Pendiente de registrar |
| Persistencia del archivo Parquet | Pendiente de registrar |
| Integridad de archivos mediante SHA-256 | Pendiente de registrar |
| Recreación y ejecución exitosa del contenedor | Pendiente de registrar |
| Regeneración de los archivos desde cero | Pendiente de registrar |

Los resultados pendientes se completarán con la evidencia obtenida en la ejecución de las pruebas.

#### 4.3.8. Explicación técnica

La persistencia se consigue mediante los siguientes bind mounts definidos en `compose.yaml`:

```yaml
volumes:
  - ./datos:/app/datos:ro
  - ./resultados:/app/resultados
```

El primer bind mount permite acceder al dataset de entrada desde el contenedor en modo de solo lectura (`ro`), evitando que el procesamiento modifique accidentalmente los datos originales.

El segundo vincula el directorio `resultados/` del host con `/app/resultados` dentro del contenedor, permitiendo que los archivos generados se almacenen directamente en el sistema de archivos del equipo anfitrión.

Por lo tanto, los resultados no dependen de la capa escribible del contenedor y permanecen accesibles incluso después de eliminarlo.

**Conclusión:** el uso de bind mounts permite separar el entorno de ejecución del almacenamiento persistente, garantizando que los resultados puedan conservarse y regenerarse independientemente del ciclo de vida de los contenedores Docker. Esta configuración favorece la reproducibilidad y la portabilidad del proyecto.

### 4.4. Diagnóstico y resolución de una falla controlada

**Objetivo:** provocar una falla sencilla en el procesamiento para comprobar cómo identificar y resolver errores mediante Docker Compose y los logs del servicio.

#### 4.4.1. Generación de la falla

Se modificó temporalmente la configuración del bind mount de entrada en el archivo `compose.yaml`.

**Configuración original:**

```yaml
- ./datos:/app/datos:ro
```

**Configuración incorrecta:**

```yaml
- ./datos:/app/datos_incorrectos:ro
```

Este cambio provocó que el dataset `turnos.csv` estuviera montado en una ubicación diferente de la esperada por el script `src/procesar.py`.

Para ejecutar el procesamiento con la configuración incorrecta se utilizó:

```bash
docker compose up --build --force-recreate
```

#### 4.4.2. Diagnóstico del error

Se consultaron los logs y el estado del servicio mediante:

```bash
docker compose logs procesamiento
docker compose ps -a
```

**Mensaje de error observado:**

grupo2-procesamiento  | ERROR de procesamiento: No se encontró el CSV de entrada: /app/datos/turnos.csv
grupo2-procesamiento  | Leyendo CSV desde: /app/datos/turnos.csv
grupo2-procesamiento exited with code 1

**Estado del contenedor:**

Exited (1)

La causa de la falla fue la diferencia entre la ruta configurada en el bind mount y la ruta utilizada por el script para leer el archivo CSV.

#### 4.4.3. Corrección de la falla

Se restauró el bind mount original:

```yaml
- ./datos:/app/datos:ro
```

Posteriormente, se recreó el contenedor y se ejecutó nuevamente el procesamiento:

```bash
docker compose up --build --force-recreate
```

**Resultado de la ejecución corregida:**

grupo2-procesamiento  | CSV procesado: /app/resultados/datos_procesados.csv (18074 bytes)
grupo2-procesamiento  | Parquet: /app/resultados/datos_procesados.parquet (7781 bytes)
grupo2-procesamiento  | Resumen: /app/resultados/resumen_especialidades.csv
grupo2-procesamiento  | Procesamiento finalizado correctamente.
grupo2-procesamiento exited with code 0

#### 4.4.4. Conclusión

Esta prueba permite demostrar que una configuración incorrecta de rutas puede impedir que un contenedor acceda a archivos disponibles en el host.

La consulta de logs y del estado del servicio mediante Docker Compose facilita la identificación de la causa del problema y permite verificar que el procesamiento vuelve a funcionar correctamente después de corregir la configuración.

La prueba se realizó sin modificar ni eliminar el archivo CSV original.