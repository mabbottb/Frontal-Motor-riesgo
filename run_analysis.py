import pandas as pd
from src import loaders
from src.engine import RiskEngine

def main():
    print("--- INICIANDO ANÁLISIS DE RIESGO ---")

    # 1. Cargar Input (Nómina Excel)
    df_nomina = loaders.load_input_nomina()
    if df_nomina.empty:
        print("❌ No se pudo cargar la nómina. Revisa el archivo Excel.")
        return

    # 2. Cargar Contexto (Parquets optimizados)
    # Gracias a la vectorización, esto debería ser muy rápido ahora
    df_empresas = loaders.load_sii_companies_data()
    df_direcciones = loaders.load_sii_addresses()
    df_empresas_history = loaders.load_sii_companies_history_data()

    if df_empresas.empty:
        print("⚠️ Advertencia: No se cargaron empresas (¿Corriste setup_data.py?)")
    
    # 3. Inicializar Motor
    engine = RiskEngine(df_empresas, df_direcciones, df_empresas_history)

    # 4. Ejecutar
    report = engine.process(df_nomina)

    # 5. Visualizar Resultados (Solo los que tienen riesgo)
    print("\n--- RESUMEN DE HALLAZGOS ---")
    findings_count = 0
    
    for item in report:
        if item['score'] > 0: # Solo mostramos si encontró algo
            findings_count += 1
            meta = item['meta']
            print(f"\n📄 Factura #{meta['factura']} | {meta['emisor']} -> {meta['deudor']}")
            print(f"   Riesgo Global: {item['status']} (Score: {item['score']})")
            
            for res in item['results']:
                if not res['passed']:
                    icon = "🔴" if res['level'] == 'HIGH' else "🟠"
                    print(f"   {icon} {res['rule_name']}: {res['msg']}")
    
    if findings_count == 0:
        print("\n✨ ¡Limpio! No se encontraron anomalías en la nómina.")
    else:
        print(f"\n⚠️ Se encontraron anomalías en {findings_count} de {len(report)} facturas.")

if __name__ == "__main__":
    main()