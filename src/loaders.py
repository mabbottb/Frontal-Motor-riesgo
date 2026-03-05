import pandas as pd
import os
from . import config
from . import utils

def load_input_nomina():
    """
    Carga y limpia la nómina de facturas desde el Excel.
    """
    path = os.path.join(config.INPUTS_DIR, config.INPUT_FILE_NAME)
    print(f"Loading Input: {path}...")
    
    try:
        df = pd.read_excel(path, sheet_name=config.SHEET_NAME, header=0)
        
        # 1. LIMPIEZA DE ENCABEZADOS (CRÍTICO)
        # Esto arregla si el Excel dice "Valor Bruto Factura " (con espacio al final)
        df.columns = df.columns.str.strip()
        
        # Limpieza filas vacías
        # Asumimos que si no hay 'Rut Emisor' (o como se llame en el raw), no sirve
        # Nota: Usamos la key original del Excel antes del rename
        col_rut_excel = [k for k, v in config.EXCEL_COL_MAPPING.items() if v == 'rut_emisor'][0]
        if col_rut_excel in df.columns:
            df = df.dropna(subset=[col_rut_excel])
            df = df[~df[col_rut_excel].astype(str).str.contains('total', case=False, na=False)]

        # 2. RENOMBRAR COLUMNAS
        df.rename(columns=config.EXCEL_COL_MAPPING, inplace=True)
        
        # Validación de columna monto
        if 'monto_factura' not in df.columns:
            print(f"⚠️ ERROR: No se encontró 'Valor Bruto Factura'. Columnas detectadas: {list(df.columns)}")
            return pd.DataFrame()

        # Normalizar RUTs
        if 'rut_emisor' in df.columns:
            df['rut_emisor_norm'] = df['rut_emisor'].apply(utils.clean_rut)
        if 'rut_deudor' in df.columns:
            df['rut_deudor_norm'] = df['rut_deudor'].apply(utils.clean_rut)
        
        # 3. LIMPIEZA DE MONTO (Formato Chileno con puntos)
        print("  ⚡ Limpiando montos...")
        
        def clean_monto_chile(val):
            """Convierte '16.290.540' -> 16290540.0"""
            if pd.isna(val): return 0
            s = str(val).strip()
            
            # Si Excel ya lo leyó como número (ej: 16290540), devolverlo float
            # Cuidado: Si es float con decimal .0, convertir a int str primero para no perderlo
            if isinstance(val, (int, float)):
                return float(val)
                
            # Si es string con puntos de miles (16.290.540)
            # 1. Eliminar $ y puntos
            s = s.replace('$', '').replace('.', '')
            # 2. (Opcional) Si hubiera decimales con coma, cambiar a punto
            s = s.replace(',', '.')
            
            try:
                return float(s)
            except ValueError:
                return 0.0

        df['monto_factura'] = df['monto_factura'].apply(clean_monto_chile)

        # DEBUG FINAL
        print(f"   Muestra Montos: {df['monto_factura'].head(3).tolist()}")
        
        print(f"Input loaded: {len(df)} invoices found.")
        return df
        
    except Exception as e:
        print(f"Error loading Excel: {e}")
        import traceback
        traceback.print_exc()
        return pd.DataFrame()
    
def load_sii_companies_data():
    """
    Carga la base optimizada en Parquet.
    """
    path = os.path.join(config.DATA_PROCESSED_DIR, "empresas.parquet")
    print(f"Loading Optimized DB: {path}...")
    
    try:
        if not os.path.exists(path):
            print("❌ No se encontró el archivo .parquet. Ejecuta 'setup_data.py' primero.")
            return pd.DataFrame()
            
        # Lectura directa, sin parseo de fechas ni limpieza (ya se hizo)
        return pd.read_parquet(path)
        
    except Exception as e:
        print(f"Error loading Companies Parquet: {e}")
        return pd.DataFrame()
    

def load_sii_addresses():
    """
    Carga la base de direcciones. 
    Retorna Serie: Index=RUT, Value=Lista de listas [[Dir, FechaInt], ...]
    """
    path = os.path.join(config.DATA_PROCESSED_DIR, "direcciones.parquet")
    
    try:
        if not os.path.exists(path):
            return pd.Series()
            
        df = pd.read_parquet(path)
        # La columna ahora se llama data_pair según el setup
        return df['data_pair'] 
        
    except Exception as e:
        print(f"Error loading Addresses Parquet: {e}")
        return pd.Series()

def load_sii_companies_history_data():
    """
    Carga el historial de comportamiento (Tramos, Ventas, Trabajadores) 2020-2024.
    Retorna un DataFrame con múltiples filas por RUT (una por año).
    """
    path = os.path.join(config.DATA_PROCESSED_DIR, "empresas_historia.parquet")
    print(f"Loading Optimized DB (History): {path}...")
    
    try:
        if not os.path.exists(path):
            print("⚠️ No se encontró el archivo history parquet. Verifica 'setup_data.py'.")
            return pd.DataFrame()
            
        # Lectura directa
        df = pd.read_parquet(path)
        
        # Opcional: Si vas a cruzar por RUT inmediatamente, podrías indexar,
        # pero al ser historial (1:N), a veces es mejor dejar el índice numérico
        # o usar MultiIndex (rut_norm, año).
        # Por simplicidad lo devolvemos plano.
        return df
        
    except Exception as e:
        print(f"Error loading Companies History Parquet: {e}")
        return pd.DataFrame()