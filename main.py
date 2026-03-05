import os
import sys
from src import config, loaders
from src.engine import RiskEngine
from src.reporter import RiskReporter

def main():
    print("==========================================")
    print("   DETECTOR DE FRAUDE EN FACTURAS v1.0    ")
    print("==========================================")

    # --- FASE 1: CARGA DE DATOS ---
    print("\n[1/3] Cargando datos...")
    
    # 1. Nómina
    df_nomina = loaders.load_input_nomina()
    if df_nomina.empty:
        print("❌ Error: No se pudo cargar la nómina. Verifica 'inputs/nomina.xlsx'.")
        return

    # 2. Contexto (Parquets)
    df_empresas = loaders.load_sii_companies_data()
    df_direcciones = loaders.load_sii_addresses()
    df_empresas_historia = loaders.load_sii_companies_history_data()
    
    if df_empresas.empty:
        print("❌ Error Crítico: No se cargó la base de empresas. Ejecuta 'setup_data.py' primero.")
        return

    # --- FASE 2: ANÁLISIS ---
    print("\n[2/3] Analizando riesgo...")
    engine = RiskEngine(df_empresas, df_direcciones, df_empresas_historia)
    results = engine.process(df_nomina)
    
    # --- FASE 3: REPORTE ---
    print("\n[3/3] Generando reporte PDF...")
    
    # Asegurar que existe directorio outputs
    output_dir = os.path.join(config.BASE_DIR, 'outputs')
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
        
    reporter = RiskReporter(output_dir)
    pdf_path = reporter.generate(results)
    
    print("\nDone! 🎉")
    print(f"El reporte está listo en:\n -> {pdf_path}")
    
    # Intentar abrir el PDF automáticamente (solo Windows)
    if os.name == 'nt':
        os.startfile(pdf_path)

if __name__ == "__main__":
    main()


# REVISAR REPORT HACER VALIDACIONES MANUALES DE CADA REGLA Y RECUPERAR EL NRO DE FACTURA
