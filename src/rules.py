import pandas as pd
from datetime import datetime
import numpy as np
from datetime import datetime, timedelta

class BaseRule:
    """Plantilla base para cualquier regla de negocio."""
    def __init__(self, context_data):
        # context_data es un dict con los DataFrames de referencia (empresas, direcciones)
        self.context = context_data

    def evaluate(self, row):
        """
        Recibe una fila (factura) y retorna el resultado del análisis.
        """
        raise NotImplementedError

# --- GRUPO 1: IDENTIDAD Y RELACIONES ---

class RuleRutMismatch(BaseRule):
    """Verifica que Emisor y Deudor no sean la misma persona/empresa."""
    def evaluate(self, row):
        # Asumimos que la normalización ya se hizo en el loader
        r_emisor = row.get('rut_emisor_norm')
        r_deudor = row.get('rut_deudor_norm')
        
        passed = r_emisor != r_deudor
        
        return {
            'rule_name': 'Cruce de RUTs (Autofacturación)',
            'passed': passed,
            'level': 'HIGH', # Alto riesgo si se factura a sí mismo
            'msg': 'OK' if passed else f'ALERTA: Emisor y Deudor son el mismo RUT ({r_emisor})'
        }

# Nota: crear verificacion de ruts con empresas y personas relacionadas
class RuleAddressMismatch(BaseRule):
    """
    Verifica si comparten alguna dirección física registrada en el SII.
    """
    def evaluate(self, row):
        addresses_db = self.context.get('addresses')
        
        r_emisor = row.get('rut_emisor_norm')
        r_deudor = row.get('rut_deudor_norm')
        
        # 1. Obtener listas
        dirs_emisor = addresses_db.get(r_emisor, []) if r_emisor in addresses_db.index else []
        dirs_deudor = addresses_db.get(r_deudor, []) if r_deudor in addresses_db.index else []
        
        # 2. Mapeos {Dirección -> Año}
        try:
            map_emisor = {d['direccion']: d['fecha'] for d in dirs_emisor}
            map_deudor = {d['direccion']: d['fecha'] for d in dirs_deudor}
        except KeyError:
            return {'rule_name': 'Coincidencia de Direcciones', 'passed': True, 'level': 'INFO', 'msg': 'Error Formato Datos'}

        # 3. Intersección
        coincidencias = set(map_emisor.keys()).intersection(set(map_deudor.keys()))
        
        passed = len(coincidencias) == 0
        
        msg = 'OK'
        if not passed:
            match_dir = list(coincidencias)[0]
            
            # Función helper para formatear "20220101" -> "2022/01/01"
            def fmt_date(val):
                s = str(val)
                if len(s) == 8:
                    return f"{s[:4]}/{s[4:6]}/{s[6:]}" # Cambiar orden si quieres DD/MM/YYYY
                return "S/F" # Sin Fecha o formato inválido (ej: 0)

            # Recuperamos los enteros y formateamos
            f_emisor = fmt_date(map_emisor.get(match_dir, 0))
            f_deudor = fmt_date(map_deudor.get(match_dir, 0))
            
            msg = f"ALERTA: Comparten dirección ({match_dir}). Reg. Emisor: {f_emisor}, Reg. Deudor: {f_deudor}"
            
        return {
            'rule_name': 'Coincidencias dentro de Todo su Historial de Direcciones',
            'passed': passed,
            'level': 'MEDIUM',
            'msg': msg
        }
    
# --- GRUPO 2: VIGENCIA TRIBUTARIA ---

class RuleTerminoGiro(BaseRule):
    """Verifica que ninguno de los involucrados tenga Término de Giro."""
    def evaluate(self, row):
        companies_db = self.context.get('companies')
        
        failures = []
        ruts_to_check = [
            ('Emisor', row.get('rut_emisor_norm')),
            ('Deudor', row.get('rut_deudor_norm'))
        ]
        
        for rol, rut in ruts_to_check:
            if rut in companies_db.index:
                fecha_tg = companies_db.loc[rut, 'fecha_tg']
                # Si existe una fecha de término (no es NaT), es un problema
                if pd.notna(fecha_tg):
                    failures.append(f"{rol} con Término de Giro el {fecha_tg.strftime('%d-%m-%Y')}")
        
        passed = len(failures) == 0
        return {
            'rule_name': 'Vigencia (Sin Término de Giro)',
            'passed': passed,
            'level': 'HIGH',
            'msg': 'OK' if passed else " / ".join(failures)
        }

# --- GRUPO 3: ANTIGÜEDAD Y COMPORTAMIENTO ---

class RuleNewCompany(BaseRule):
    """
    Verifica antigüedad mínima para un rol específico.
    """
    def __init__(self, context_data, role, min_months):
        super().__init__(context_data)
        self.role = role # 'emisor' o 'deudor'
        self.min_months = min_months

    def evaluate(self, row):
        companies_db = self.context.get('companies')
        rut_col = f"rut_{self.role}_norm"
        rut = row.get(rut_col)
        
        months_active = 999 # Default seguro si no hay info
        found_info = False
        
        if rut in companies_db.index:
            start_date = companies_db.loc[rut, 'fecha_inicio']
            if pd.notna(start_date):
                found_info = True
                # Calculamos contra la fecha de emisión de la factura
                ref_date = row.get('fecha_emision')
                if pd.isna(ref_date): ref_date = datetime.now()
                
                # Diferencia en meses aproximada
                diff = ref_date - start_date
                months_active = diff.days / 30.44
        
        passed = months_active >= self.min_months
        
        msg = f"OK ({int(months_active)} meses)"
        if not passed:
            msg = f"Riesgo: {self.role.capitalize()} tiene solo {int(months_active)} meses"
        if not found_info:
            msg = "Info: RUT no encontrado en SII (Sin fecha inicio)"

        return {
            'rule_name': f'Antigüedad {self.role.capitalize()} > {self.min_months}m',
            'passed': passed,
            'level': 'MEDIUM',
            'msg': msg
        }

class RuleCombinedNew(BaseRule):
    """
    Alerta FUERTE si AMBOS (Emisor y Deudor) son nuevos (< 12 meses).
    """
    def evaluate(self, row):
        companies_db = self.context.get('companies')
        
        def get_months(rut, ref_date):
            if rut not in companies_db.index: return 999
            start = companies_db.loc[rut, 'fecha_inicio']
            if pd.isna(start): return 999
            return (ref_date - start).days / 30.44

        ref_date = row.get('fecha_emision', datetime.now())
        
        age_emisor = get_months(row.get('rut_emisor_norm'), ref_date)
        age_deudor = get_months(row.get('rut_deudor_norm'), ref_date)
        
        # Condición de Falla: AMBOS son menores a 12 meses
        fail_condition = (age_emisor < 12) and (age_deudor < 12)
        
        msg = "OK"
        if fail_condition:
            msg = f"ALERTA ROJA: Emisor ({int(age_emisor)}m) y Deudor ({int(age_deudor)}m) son recientes"

        return {
            'rule_name': 'Alerta Combinada (Ambas con menos de 12 meses de antiguedad)',
            'passed': not fail_condition,
            'level': 'HIGH',
            'msg': msg
        }
    
# --- GRUPO 4 ---
class RuleWorkerCount(BaseRule):
    def evaluate(self, row):
        history_db = self.context.get('companies_history') 
        rut_emisor = row.get('rut_emisor_norm')
        
        workers = 0
        found_info = False
        last_year_found = None

        if rut_emisor in history_db.index:
            rut_data = history_db.loc[[rut_emisor]] 
            
            if isinstance(rut_data, pd.DataFrame) and not rut_data.empty:
                # Ya ordenamos en setup_data, tomamos el primero (más reciente)
                latest_record = rut_data.iloc[0]
                
                # USAMOS LOS NOMBRES NORMALIZADOS
                workers = latest_record.get('num_trabajadores', 0)
                last_year_found = latest_record.get('anio_comercial')
                found_info = True

            elif isinstance(rut_data, pd.Series):
                workers = rut_data.get('num_trabajadores', 0)
                last_year_found = rut_data.get('anio_comercial')
                found_info = True
        
        # ... (El resto de la lógica de evaluación sigue igual) ...
        passed = workers > 0
        
        if passed:
             msg = f"OK: {workers} trabajadores (Año {last_year_found})"
             level = 'LOW'
        else:
            if found_info:
                msg = f"ALERTA: 0 trabajadores declarados en {last_year_found}"
                level = 'HIGH'
            else:
                msg = "ALERTA: Sin historial de trabajadores (RUT no encontrado)"
                level = 'HIGH' 
                passed = False

        return {
            'rule_name': 'Solidez (Nº Trabajadores > 0)',
            'passed': passed,
            'level': level,
            'msg': msg
        }


class RuleAddressStability(BaseRule):
    """
    Verifica estabilidad: Cuenta cambios de dirección en los últimos 12 meses
    basándose en la fecha del registro en SII.
    """
    def __init__(self, context_data, max_changes=1):
        super().__init__(context_data)
        self.max_changes = max_changes

    def evaluate(self, row):
        addresses_db = self.context.get('addresses') # Serie: RUT -> [[Dir, FechaInt], ...]
        rut_emisor = row.get('rut_emisor_norm')
        
        changes_12m = 0
        
        # Definir fecha de corte (Hoy - 1 año) en formato entero YYYYMMDD
        # Usamos datetime para restar y luego formatear
        cutoff_date = int((datetime.now() - timedelta(days=365)).strftime('%Y%m%d'))

        if rut_emisor in addresses_db.index:
            history = addresses_db.loc[rut_emisor] # Lista de listas
            
            # history es algo como: [['AVENIDA 1', 20220101], ['CALLE 2', 20240501]]
            
            # Filtramos y contamos
            for item in history:
                # item[0] es direccion, item[1] es fecha (int)
                fecha_registro = item['fecha']
                if fecha_registro >= cutoff_date:
                    changes_12m += 1
        
        passed = changes_12m <= self.max_changes
        
        msg = f"OK ({changes_12m} cambios en los últimos 12 meses)"
        if not passed:
            msg = f"ALERTA: Alta inestabilidad ({changes_12m} cambios en últimos 12 meses)"

        return {
            'rule_name': 'Estabilidad Domiciliaria',
            'passed': passed,
            'level': 'MEDIUM',
            'msg': msg
        }
    

class RuleInvoiceVsSalesBracket(BaseRule):
    """
    Verifica que el monto de la factura no supere el 10% del límite INFERIOR
    del tramo de ventas declarado por la empresa en el SII.
    """
    # Valor UF referencia (Idealmente mover a config o cargar dinámicamente)
    UF_VALUE = 39800 

    # Mapa de Límite Inferior (en UF) según ID de tramo
    # ID 1 suele ser "Sin Información" o "Sin Ventas", definimos límite 0.
    TRAMOS_LIMITES_UF = {
        1: 0,          # Sin Info / Sin Ventas
        2: 0.01,       # Micro 1
        3: 200.01,     # Micro 2
        4: 600.01,     # Micro 3
        5: 2400.01,    # Pequeña 1
        6: 5000.01,    # Pequeña 2
        7: 10000.01,   # Pequeña 3
        8: 25000.01,   # Mediana 1
        9: 50000.01,   # Mediana 2
        10: 100000.01, # Grande 1
        11: 200000.01, # Grande 2
        12: 600000.01, # Grande 3
        13: 1000000.01 # Grande 4
    }

    def evaluate(self, row):
        history_db = self.context.get('companies_history')
        rut_emisor = row.get('rut_emisor_norm')
        monto_factura = row.get('monto_factura', 0)
        
        limit_uf = 0
        tramo_id = 0
        anio_dato = 0
        found_info = False

        if rut_emisor in history_db.index:
            # history_db puede ser DataFrame o Series dependiendo de si hay duplicados en el indice
            # Aunque en setup hicimos sort y unique por rut/año, si usas .loc en un indice no unico devuelve DF
            rut_data = history_db.loc[rut_emisor] 
            
            # Normalización para obtener el registro más reciente (fila 0)
            if isinstance(rut_data, pd.DataFrame):
                latest = rut_data.iloc[0]
            else:
                latest = rut_data
            
            tramo_id = int(latest.get('tramo_ventas', 1))
            anio_dato = latest.get('anio_comercial', 0)
            
            # Obtener limite inferior del mapa
            limit_uf = self.TRAMOS_LIMITES_UF.get(tramo_id, 0)
            found_info = True

        # Conversión de Límite UF a Pesos
        limit_clp = limit_uf * self.UF_VALUE
        
        # --- LÓGICA DE REGLA ---
        # Calculamos que porcentaje representa la factura del piso de ventas anual
        
        # Caso A: No hay info o tramo es 0/1 -> Riesgo Alto si factura > 0
        if not found_info or limit_clp == 0:
            passed = False
            ratio = 0
            if not found_info:
                msg = "ALERTA: Empresa sin información de tramo de ventas."
            else:
                msg = f"ALERTA: Empresa declara 'Sin Ventas' o tramo desconocido (ID {tramo_id})."
            level = 'HIGH'

        else:
            # Caso B: Hay tramo válido
            ratio = monto_factura / limit_clp
            
            # Umbral del 10% (0.10)
            passed = ratio <= 0.10
            
            pct_legible = round(ratio * 100, 2)
            limit_clp_fmt = "{:,.0f}".format(limit_clp).replace(",", ".")
            monto_fmt = "{:,.0f}".format(monto_factura).replace(",", ".")
            
            if passed:
                msg = f"OK: Factura es el {pct_legible}% del piso de ventas (Tramo ID {tramo_id} - Año {anio_dato})."
                level = 'LOW'
            else:
                msg = (f"ALERTA: Sobreenudamiento. Factura (${monto_fmt}) es el {pct_legible}% "
                       f"del piso de ventas anual del tramo (${limit_clp_fmt}).")
                level = 'HIGH'

        return {
            'rule_name': 'Consistencia Ventas vs Factura',
            'passed': passed,
            'level': level,
            'msg': msg
        }
    

class RuleSalesBracketMin(BaseRule):
    """
    Verifica que el tramo de ventas declarado por la empresa en el SII sea mayor o igual 
    a un umbral mínimo definido (ej: Tramo 5 para empresas medianas).
    """
    def __init__(self, context_data, role, salesBracket):
        super().__init__(context_data)
        self.role = role # 'emisor' o 'deudor'
        self.min_bracket = salesBracket

    def evaluate(self, row):
        history_db = self.context.get('companies_history')
        rut_col = f"rut_{self.role}_norm"
        rut = row.get(rut_col)
        
        tramo_actual = 0
        anio_dato = None
        found_info = False

        if rut in history_db.index:
            rut_data = history_db.loc[rut]
            
            # Manejo de consistencia: .loc devuelve DataFrame si hay duplicados, Series si es único
            if isinstance(rut_data, pd.DataFrame):
                # Asumimos que los datos vienen ordenados por año descendente en el loader
                latest = rut_data.iloc[0]
            else:
                latest = rut_data
            
            # Extracción segura de datos
            val_tramo = latest.get('tramo_ventas', 0)
            tramo_actual = int(val_tramo) if pd.notna(val_tramo) else 0
            anio_dato = latest.get('anio_comercial', 'S/F')
            found_info = True

        # --- EVALUACIÓN ---
        passed = False
        level = 'HIGH'
        msg = ""

        if not found_info:
            msg = f"ALERTA: RUT de {self.role} no encontrado en base histórica (Sin Info)."
        else:
            # Lógica: El tramo actual debe ser mayor o igual al mínimo requerido
            # Nota: Asumimos que ID más alto = Mayor venta
            if tramo_actual >= self.min_bracket:
                passed = True
                level = 'LOW'
                msg = f"OK: Tramo {tramo_actual} cumple mínimo {self.min_bracket} (Datos {anio_dato})."
            else:
                msg = f"RIESGO: {self.role.capitalize()} tiene Tramo {tramo_actual}, inferior al requerido ({self.min_bracket})."
                level = 'MEDIUM' # Ajustable según severidad

        return {
            'rule_name': f'Solidez Ventas {self.role.capitalize()} (Min Tramo {self.min_bracket})',
            'passed': passed,
            'level': level,
            'msg': msg
        }