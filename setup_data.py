
import pandas as pd
import os
import numpy as np
from src import config

def convert_companies_fast():
    raw_path = os.path.join(config.DATA_RAW_DIR, config.FILE_NOMBRES_PJ)
    processed_path = os.path.join(config.DATA_PROCESSED_DIR, "empresas.parquet")
    
    print(f"🚀 Procesando {config.FILE_NOMBRES_PJ} (Modo Vectorizado)...")
    
    try:
        # 1. Carga Rápida
        # Especificamos dtypes para que pandas no tenga que "adivinar" y use menos memoria
        df = pd.read_csv(
            raw_path, 
            sep=config.SII_SEPARATOR, 
            encoding=config.SII_ENCODING,
            on_bad_lines='skip',
            low_memory=False,
            dtype={'RUT': str, 'DV': str} # Forzamos lectura como string
        )
        
        print("  ⚡ Vectorizando RUTs...")
        # VECTORIZACIÓN 1: Concatenación y Reemplazo masivo (C-speed)
        # Rellenamos nulos con vacío, unimos y limpiamos caracteres no alfanuméricos
        df['rut_norm'] = (df['RUT'].fillna('').str.strip() + df['DV'].fillna('').str.strip().str.upper())
        # Eliminamos puntos y guiones de golpe en toda la columna
        df['rut_norm'] = df['rut_norm'].str.replace(r'[^0-9K]', '', regex=True)

        print("  ⚡ Vectorizando Fechas...")
        # VECTORIZACIÓN 2: to_datetime nativo sobre toda la serie
        # errors='coerce' convierte los errores en NaT automáticamente sin detener el proceso
        df['fecha_inicio'] = pd.to_datetime(df['FECHA_INICIO_VIG'], errors='coerce', dayfirst=True)
        df['fecha_tg'] = pd.to_datetime(df['FECHA_TG_VIG'], errors='coerce', dayfirst=True)
        
        # Selección y filtrado final
        # Eliminamos filas donde el RUT haya quedado vacío tras la limpieza
        df = df[df['rut_norm'] != '']
        
        df_final = df[['rut_norm', 'fecha_inicio', 'fecha_tg', 'RAZON_SOCIAL']].set_index('rut_norm')
        
        print(f"  💾 Guardando Parquet comprimido...")
        df_final.to_parquet(processed_path)
        print("✅ Empresas procesadas en tiempo récord.")
        
    except Exception as e:
        print(f"❌ Error: {e}")


def convert_addresses_fast():
    raw_path = os.path.join(config.DATA_RAW_DIR, config.FILE_DOMICILIOS)
    processed_path = os.path.join(config.DATA_PROCESSED_DIR, "direcciones.parquet")
    
    print(f"🚀 Procesando {config.FILE_DOMICILIOS} con FECHAS...")
    
    try:
        # 1. Carga Selectiva (Solo lo necesario)
        usecols = ['RUT', 'DV', 'FECHA', 'CALLE', 'NUMERO', 'DEPARTAMENTO', 'COMUNA']
        df = pd.read_csv(
            raw_path, 
            sep=config.SII_SEPARATOR, 
            encoding=config.SII_ENCODING,
            usecols=usecols, # Optimizacion de memoria
            on_bad_lines='skip',
            dtype=str # Todo como string para manipular rapido
        )
        
        print("  ⚡ Normalizando datos...")

        # 2. Rut Normalizado
        df['rut_norm'] = (df['RUT'].fillna('').str.strip() + df['DV'].fillna('').str.strip().str.upper())
        df['rut_norm'] = df['rut_norm'].str.replace(r'[^0-9K]', '', regex=True)
        
        # 3. Tratamiento de Fecha
        print("   ⚡ Procesando Fechas...")
        
        # 1. Convertimos a string y forzamos limpieza de espacios o nulos
        df['FECHA_STR'] = df['FECHA'].fillna('').astype(str).str.strip()
        
        # 2. Eliminamos caracteres no numéricos comunes en fechas (guiones, slashes, puntos)
        # Esto convierte '2022-01-01' o '2022/01/01' en '20220101'
        df['FECHA_CLEAN'] = df['FECHA_STR'].str.replace(r'[-/.]', '', regex=True)
        
        # 3. (Opcional) Si el formato viene como DD-MM-YYYY y lo quieres como YYYYMMDD,
        # necesitarías usar pd.to_datetime primero. Si el orden ya es YYYY... omitir este if.
        # df['dt_obj'] = pd.to_datetime(df['FECHA_STR'], errors='coerce')
        # df['FECHA_CLEAN'] = df['dt_obj'].dt.strftime('%Y%m%d').fillna('0')

        # 4. Ahora sí convertimos a numérico
        df['fecha_int'] = pd.to_numeric(df['FECHA_CLEAN'], errors='coerce').fillna(0).astype(int)

        # 4. Construcción Dirección (Vectorizada)
        cols_dir = ['CALLE', 'NUMERO', 'DEPARTAMENTO', 'COMUNA']
        for col in cols_dir:
            df[col] = df[col].fillna('').str.strip()
            
        df['direccion_completa'] = (
            df['CALLE'] + " " + df['NUMERO'] + " " + 
            df['DEPARTAMENTO'] + " " + df['COMUNA']
        ).str.upper().str.replace(r'\s+', ' ', regex=True).str.strip()

        print("  ⚡ Estructurando Datos (Pairing)...")
        
        pair_data = [
            {'direccion': d, 'fecha': f} for d, f in zip(df['direccion_completa'], df['fecha_int'])
        ]
        df['data_pair'] = pair_data

        print("  ⚡ Agrupando (GroupBy)...")
        # Ahora al agrupar, obtendremos una lista de listas: [ [Dir1, 20200101], [Dir2, 20210505] ]
        df_grouped = df.groupby('rut_norm')['data_pair'].apply(list).to_frame()
        
        print(f"  💾 Guardando Parquet...")
        df_grouped.to_parquet(processed_path)
        print("✅ Base de Direcciones con Fechas lista.")
        
    except Exception as e:
        print(f"❌ Error: {e}")

def convert_companies_history_fast():
    raw_path = os.path.join(config.DATA_RAW_DIR, config.FILE_EMPRESAS_PJ)
    processed_path = os.path.join(config.DATA_PROCESSED_DIR, "empresas_historia.parquet")
    
    print(f"🚀 Procesando {config.FILE_EMPRESAS_PJ}...")
    
    try:
        # 1. Lectura
        df = pd.read_csv(
            raw_path, 
            sep='\t',            
            encoding='utf-8',    
            on_bad_lines='skip',
            low_memory=False,
            dtype=str            
        )
        
        # 2. Renombrar columnas
        # Agregamos 'Tramo según ventas' -> 'tramo_ventas'
        rename_map = {
            'RUT': 'rut',
            'DV': 'dv',
            'Año comercial': 'anio_comercial', 
            'Número de trabajadores dependie': 'num_trabajadores',
            'Tramo según ventas': 'tramo_ventas'  # <--- NUEVO CAMPO
        }
        
        df.columns = df.columns.str.strip()
        df.rename(columns=rename_map, inplace=True)
        
        # 3. Validación y Fallback de Encoding
        if 'num_trabajadores' not in df.columns or 'tramo_ventas' not in df.columns:
            print("⚠️ Encoding UTF-8 no limpió los nombres, intentando mapa alternativo...")
            rename_map_dirty = {
                'AÃ±o comercial': 'anio_comercial',
                'NÃºmero de trabajadores dependie': 'num_trabajadores',
                'Tramo segÃºn ventas': 'tramo_ventas' # <--- POSIBLE ERROR DE ENCODING
            }
            df.rename(columns=rename_map_dirty, inplace=True)

        # 4. Limpieza y Tipos
        print("  ⚡ Vectorizando y limpiando...")
        
        df['rut_norm'] = (df['rut'].fillna('').str.strip() + df['dv'].fillna('').str.strip().str.upper())
        df['rut_norm'] = df['rut_norm'].str.replace(r'[^0-9K]', '', regex=True)
        
        # Conversión numérica segura
        df['num_trabajadores'] = pd.to_numeric(df['num_trabajadores'], errors='coerce').fillna(0).astype(int)
        df['anio_comercial'] = pd.to_numeric(df['anio_comercial'], errors='coerce').fillna(0).astype(int)
        df['tramo_ventas'] = pd.to_numeric(df['tramo_ventas'], errors='coerce').fillna(0).astype(int) # <--- NUEVO

        # 5. Selección final
        # Agregamos tramo_ventas al subset
        df_final = df[['rut_norm', 'anio_comercial', 'num_trabajadores', 'tramo_ventas']]
        df_final = df_final[df_final['rut_norm'] != '']
        
        # Ordenar: RUT ascendente, Año descendente (el más reciente primero)
        df_final = df_final.sort_values(['rut_norm', 'anio_comercial'], ascending=[True, False])

        print(f"  💾 Guardando Parquet Histórico ({len(df_final)} registros)...")
        df_final.to_parquet(processed_path, index=False)
        print("✅ Historial procesado ÉXITOSAMENTE.")

    except Exception as e:
        print(f"❌ Error crítico: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    if not os.path.exists(config.DATA_PROCESSED_DIR):
        os.makedirs(config.DATA_PROCESSED_DIR)
    
    # convert_companies_fast()
    # convert_addresses_fast()
    convert_companies_history_fast()