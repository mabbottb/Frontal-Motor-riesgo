import os

# Rutas Base
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_RAW_DIR = os.path.join(BASE_DIR, 'data', 'raw')
DATA_PROCESSED_DIR = os.path.join(BASE_DIR, 'data', 'processed')
INPUTS_DIR = os.path.join(BASE_DIR, 'inputs')

# Archivos SII (Nombres exactos)
FILE_NOMBRES_PJ = "PUB_NOMBRES_PJ.txt"
FILE_DOMICILIOS = "PUB_NOM_DOMICILIO.txt"
# Nuevo archivo solicitado:
FILE_EMPRESAS_PJ = "PUB_EMPRESAS_PJ_2020_A_2024.txt" 

# Configuración del Excel de Input
INPUT_FILE_NAME = "FRONTAL  03-03-2026.xlsx"  
SHEET_NAME = "FRONTAL"

# Mapeo de columnas del Excel (Nombre en Excel -> Nombre interno estandarizado)
EXCEL_COL_MAPPING = {
    "Rut Emisor": "rut_emisor",
    "Rut Deudor": "rut_deudor",
    "Fecha de Emisión": "fecha_emision",
    "Nombre Emisor": "nombre_emisor", 
    "Nombre Deudor": "nombre_deudor",
    "N° Factura": "num_factura",
    "Valor Bruto Factura": "monto_factura"
}

# Codificación y Separadores
SII_ENCODING = 'latin-1' 
SII_SEPARATOR = '\t' # Verifica si es tabulación o punto y coma (;)

# --- NUEVAS CONSTANTES DE COLUMNAS RAW ---
# Nombres exactos como vienen en el TXT del SII (ajustar si difieren)
RAW_COL_TRABAJADORES = "Número de trabajadores dependie" 
RAW_COL_ANIO_COMERCIAL = "Año Comercial" # Para filtrar el último año disponible

# EXCEL_COL_MAPPING = {
#     'Rut Emisor': 'rut_emisor',           # <--- ESTA ES LA LÍNEA QUE FALTA
#     'Rut Deudor': 'rut_deudor',
#     'N° Factura': 'folio',
#     'Valor Bruto Factura': 'monto_factura'  # Clave exacta del Excel
#     # ... tus otras columnas
# }