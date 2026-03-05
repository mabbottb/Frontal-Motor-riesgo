# Detector de Riesgo en Facturas (Fraud Detection Engine)

Este proyecto implementa un motor de reglas automatizado para detectar anomalías y riesgos en nóminas de facturas. Utiliza bases de datos del SIIoptimizadas en formato Parquet para realizar validaciones cruzadas de alta velocidad.

## 0. Diagrama del Directorio

```text
PROYECTO_RAIZ/
│
├── main.py                     # Script principal (Ejecuta el análisis)
├── setup_data.py               # Script de ETL (Genera los .parquet)
├── README.md                   # Documentación del proyecto
│
├── src/                        # Código fuente del motor
│   ├── __init__.py
│   ├── config.py               # Configuración central (Rutas, constantes)
│   ├── engine.py               # Orquestador de reglas de riesgo
│   ├── loaders.py              # Cargadores de datos (Excel y Parquet)
│   ├── reporter.py             # Generador de reportes PDF
│   ├── rules.py                # Lógica de validación (Reglas de negocio)
│   └── utils.py                # Utilitarios (Limpieza RUT, fechas)
│
├── inputs/                     # Carpeta de entrada para nóminas
│   └── FRONTAL06-01-2026.xlsx  # Archivo Excel a procesar
│
├── outputs/                    # Carpeta de salida (Generada automáticamente)
│   └── Reporte_Riesgo_YYYYMMDD.pdf
│
└── data/                       # Almacenamiento de bases de datos
    ├── raw/                    # Datos crudos del SII (TXT/CSV)
    │   ├── PUB_NOMBRES_PJ.txt
    │   ├── PUB_NOM_DOMICILIO.txt
    │   └── PUB_EMPRESAS_PJ_2020_A_2024.txt
    │
    └── processed/              # Datos optimizados (Parquet)
        ├── empresas.parquet
        ├── direcciones.parquet
        └── empresas_historia.parquet

## 1. Descripción del Flujo

El sistema opera bajo una arquitectura de **ETL + Pipeline de Reglas**.

1.  **Setup (ETL):** Los datos crudos (TXTs del SII) se procesan, limpian y vectorizan una única vez, guardándose como archivos `.parquet` optimizados.
2.  **Runtime:**
    * Se carga la **Nómina de Facturas** (Excel) y se normalizan sus datos (RUTs, montos).
    * Se cargan las **Bases de Contexto** en memoria.
    * El **Engine** itera sobre cada factura, sometiéndola a un pipeline de reglas configurables.
    * Se genera un **Reporte PDF** con score de riesgo y alertas específicas.

```ascii
[ DATA RAW ]      
     |                  
[ setup_data ]      [ NÓMINA EXCEL ]
     |                  |
 [ PARQUETS ] ----> [ loaders ]
                        |
                  [ ENGINE ] <---- ( rules.py )
                        |
                  [ RESULTADOS ]
                        |
                  [ REPORTER ]
                        |
                  [ REPORT.PDF ]
```
## 2. Estructura del Proyecto

Los componentes principales se encuentran organizados modularmente en `src/`:

* **`main.py`**: Punto de entrada. Orquesta la carga, ejecución del engine y generación del reporte.
* **`setup_data.py`**: Script de ETL. Convierte archivos crudos (TXT/CSV) a Parquet optimizado.
* **`src/config.py`**: Configuración centralizada (Rutas, constantes, mapeo de columnas Excel).
* **`src/loaders.py`**: Maneja la ingestión de datos (Excel input y Parquets de contexto).
* **`src/utils.py`**: Funciones auxiliares para limpieza de RUTs, normalización de texto y manejo de fechas.
* **`src/engine.py`**: Motor de riesgo. Administra el contexto y ejecuta el pipeline de reglas secuencialmente.
* **`src/rules.py`**: Lógica de negocio. Contiene la clase `BaseRule` y todas las implementaciones de validación.
* **`src/reporter.py`**: Generador de PDFs basado en `fpdf`, visualiza los hallazgos.

## 3. Guía de Extensión

Esta sección detalla cómo escalar el sistema agregando nuevas fuentes de información o nuevas lógicas de validación.

### A. Cómo integrar una Nueva Base de Datos

Si necesitas cruzar información con una nueva fuente (ej. Boletín Concursal, Lista Negra):

1.  **Configuración:** Agrega la ruta del archivo raw y processed en `src/config.py`.
2.  **ETL (Setup):** En `setup_data.py`, crea una función `convert_new_db_fast()` que lea el raw, normalice los RUTs (`rut_norm`) y guarde el `.parquet`.
3.  **Loader:** En `src/loaders.py`, crea la función de carga:

    ```python
    def load_new_db():
        path = os.path.join(config.DATA_PROCESSED_DIR, "nueva_db.parquet")
        if not os.path.exists(path): return pd.DataFrame()
        return pd.read_parquet(path)
    ```

4.  **Inyección:** En `main.py`, carga el dataframe y pásalo al constructor del `RiskEngine`.
5.  **Contexto:** En `src/engine.py`, asegúrate de añadir este dataframe al diccionario `self.context` en el `__init__`.

### B. Cómo agregar una Nueva Regla de Riesgo

Para implementar una nueva lógica de validación:

1.  **Definición:** Abre `src/rules.py`.
2.  **Herencia:** Crea una clase que herede de `BaseRule`.
3.  **Lógica:** Implementa el método `evaluate(self, row)`. Debes retornar un diccionario con la estructura estándar.

**Ejemplo de implementación:**

```python
# src/rules.py

class RuleMontoSospechoso(BaseRule):
    """Alerta si el monto supera un umbral fijo."""
    
    def __init__(self, context, max_amount=100000000):
        super().__init__(context)
        self.max_amount = max_amount

    def evaluate(self, row):
        monto = row.get('monto_factura', 0)
        passed = monto < self.max_amount
        
        return {
            'rule_name': 'Monto Excesivo',
            'passed': passed,
            'level': 'HIGH',  # Opciones: 'HIGH', 'MEDIUM', 'LOW'
            'msg': 'OK' if passed else f'ALERTA: Monto ${monto} excede el límite permitido.'
        }
```

Activación: Registra la nueva regla en el pipeline dentro de src/engine.py:
```python
# src/engine.py

self.pipeline = [
    # ... reglas existentes ...
    rules.RuleMontoSospechoso(self.context, max_amount=50000000), # <--- Nueva Regla
]
```