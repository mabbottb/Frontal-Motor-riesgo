import pandas as pd
import re

def clean_rut(rut):
    """
    Estandariza un RUT: elimina puntos, guiones, espacios y deja la K mayúscula.
    Ejemplo: '12.345.678-k ' -> '12345678K'
    """
    if pd.isna(rut):
        return None
    
    rut_str = str(rut).upper().strip()
    # Eliminar todo lo que no sea número o K
    rut_limpio = re.sub(r'[^0-9K]', '', rut_str)
    
    # Manejo básico de ceros a la izquierda si fuera necesario
    return rut_limpio

def normalize_text(text):
    """
    Limpia strings para comparaciones: mayúsculas, sin espacios extra.
    """
    if pd.isna(text):
        return ""
    return str(text).strip().upper()

def create_address_string(row):
    """
    Crea un string único de dirección basado en las columnas del SII.
    Útil para comparar direcciones.
    """
    components = [
        str(row.get('CALLE', '')).strip(),
        str(row.get('NUMERO', '')).strip(),
        str(row.get('DEPARTAMENTO', '')).strip(),
        str(row.get('COMUNA', '')).strip()
    ]
    # Unir ignorando vacíos y pasar a mayúsculas
    full_address = " ".join([c for c in components if c and c != 'nan'])
    return normalize_text(full_address)

def parse_sii_date(date_val):
    if pd.isna(date_val):
        return pd.NaT
    try:
        # Forzamos dayfirst=True para formato chileno (DD-MM-AAAA)
        return pd.to_datetime(date_val, dayfirst=True, errors='coerce')
    except:
        return pd.NaT