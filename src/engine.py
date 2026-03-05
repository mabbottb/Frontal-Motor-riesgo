import pandas as pd
from . import rules

class RiskEngine:
    def __init__(self, companies_df, addresses_df, companies_history_df):
        """
        Inicializa el motor con los datos de contexto (Parquets cargados).
        """

        if 'rut_norm' in companies_history_df.columns:
            print("⚙️ Indexando historial por RUT para búsqueda rápida...")
            companies_history_df = companies_history_df.set_index('rut_norm')
            
        self.context = {
            'companies': companies_df,
            'addresses': addresses_df,
            'companies_history': companies_history_df
        }
        
        # Aquí REGISTRAMOS las reglas que queremos activar
        self.pipeline = [
            rules.RuleRutMismatch(self.context),       # Rut Emisor != Rut Deudor
            rules.RuleAddressMismatch(self.context),   # Direcciones diferentes
            rules.RuleTerminoGiro(self.context),       # Sin término de giro
            rules.RuleNewCompany(self.context, 'emisor', 6), # Emisor > 6 meses
            rules.RuleNewCompany(self.context, 'deudor', 36), # Deudor > 6 meses
            rules.RuleCombinedNew(self.context),      # Ambas < 12 meses
            rules.RuleWorkerCount(self.context),
            rules.RuleAddressStability(self.context),
            rules.RuleInvoiceVsSalesBracket(self.context),
            rules.RuleSalesBracketMin(self.context, 'deudor', 10)
        ]

    def process(self, df_nomina):
        """
        Ejecuta todas las reglas sobre el DataFrame de nómina.
        Retorna una lista de diccionarios con el detalle completo.
        """
        full_report = []
        
        total = len(df_nomina)
        print(f"⚙️ Analizando {total} documentos...")

        for idx, row in df_nomina.iterrows():
            # Estructura del resultado por factura
            invoice_result = {
                'meta': {
                    'index': idx,
                    'factura': row.get('num_factura'),
                    'emisor': row.get('nombre_emisor'),
                    'deudor': row.get('nombre_deudor'),
                    'monto': row.get('monto')
                },
                'results': [],
                'score': 0,
                'status': 'OK'
            }
            
            risk_score = 0
            has_failures = False
            
            # Ejecutar cada regla
            for rule in self.pipeline:
                res = rule.evaluate(row)
                invoice_result['results'].append(res)
                
                if not res['passed']:
                    has_failures = True
                    # Sistema de puntaje simple
                    points = 2 if res['level'] == 'HIGH' else 1
                    risk_score += points

            invoice_result['score'] = risk_score
            if has_failures:
                if risk_score >= 2:
                    invoice_result['status'] = 'HIGH RISK'
                else:
                    invoice_result['status'] = 'WARNING'
            
            full_report.append(invoice_result)

        print("✅ Análisis finalizado.")
        return full_report