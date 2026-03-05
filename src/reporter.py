from fpdf import FPDF
from datetime import datetime
import os

class RiskPDF(FPDF):
    def header(self):
        # Encabezado en cada página
        self.set_font('Helvetica', 'B', 10)
        self.cell(0, 10, 'Reporte de Análisis de Riesgo - Facturas', align='R', new_x="LMARGIN", new_y="NEXT")
        self.ln(5)

    def footer(self):
        # Pie de página
        self.set_y(-15)
        self.set_font('Helvetica', 'I', 8)
        self.cell(0, 10, f'Página {self.page_no()}/{{nb}}', align='C')

class RiskReporter:
    def __init__(self, output_folder):
        self.output_folder = output_folder

    def generate(self, analysis_results):
        pdf = RiskPDF()
        pdf.alias_nb_pages()
        pdf.add_page()
        
        # --- 1. RESUMEN EJECUTIVO ---
        self._draw_summary(pdf, analysis_results)
        
        # --- 2. DETALLE POR FACTURA ---
        #pdf.add_page()
        pdf.ln(10)
        pdf.set_font('Helvetica', 'B', 14)
        pdf.cell(0, 10, 'Detalle de Facturas', new_x="LMARGIN", new_y="NEXT")
        pdf.ln(5)
        
        for item in analysis_results:
            self._draw_invoice_block(pdf, item)
            pdf.ln(5) # Espacio entre facturas

        # Guardar archivo
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"Reporte_Riesgo_{timestamp}.pdf"
        filepath = os.path.join(self.output_folder, filename)
        
        try:
            pdf.output(filepath)
            print(f"📄 Reporte generado exitosamente: {filepath}")
            return filepath
        except PermissionError:
            print(f"❌ Error: No se pudo guardar el PDF. Cierra el archivo si lo tienes abierto.")
            return filepath

    def _draw_summary(self, pdf, results):
        total = len(results)
        high_risk = len([r for r in results if r['status'] == 'HIGH RISK'])
        warnings = len([r for r in results if r['status'] == 'WARNING'])
        clean = total - high_risk - warnings
        
        pdf.set_font('Helvetica', 'B', 16)
        pdf.cell(0, 10, 'Resumen Ejecutivo', new_x="LMARGIN", new_y="NEXT")
        pdf.ln(5)
        
        # Caja de Estadísticas
        pdf.set_font('Helvetica', '', 12)
        pdf.cell(50, 10, f'Total Documentos: {total}', new_x="LMARGIN", new_y="NEXT")
        
        pdf.set_text_color(200, 0, 0) # Rojo
        pdf.cell(50, 10, f'Alto Riesgo: {high_risk}', new_x="LMARGIN", new_y="NEXT")
        
        pdf.set_text_color(255, 140, 0) # Naranja
        pdf.cell(50, 10, f'Con Advertencias: {warnings}', new_x="LMARGIN", new_y="NEXT")
        
        pdf.set_text_color(0, 128, 0) # Verde
        pdf.cell(50, 10, f'Sin Hallazgos: {clean}', new_x="LMARGIN", new_y="NEXT")
        
        pdf.set_text_color(0, 0, 0) # Reset color

    def _draw_invoice_block(self, pdf, item):
        # Usamos .get({}, {}) para proteger si 'meta' viene vacío
        meta = item.get('meta', {})
        status = item.get('status', 'UNKNOWN')
        
        # 1. Color del encabezado según riesgo
        if status == 'HIGH RISK':
            pdf.set_fill_color(255, 200, 200) # Rojo claro
        elif status == 'WARNING':
            pdf.set_fill_color(255, 235, 205) # Naranja claro
        else:
            pdf.set_fill_color(240, 255, 240) # Verde claro

        # Aseguramos que el cursor esté a la izquierda
        pdf.set_x(pdf.l_margin)

        # --- CORRECCIÓN DE SEGURIDAD PARA DATOS ---
        # 2. Extracción segura de datos (evita KeyError)
        
        # ID: Intenta buscar 'factura', si no 'folio', si no 'S/N'
        factura_id = meta.get('factura', meta.get('folio', 'S/N'))
        
        # Emisor/Deudor
        emisor_name = meta.get('emisor', 'Desconocido')
        deudor_name = meta.get('deudor', 'Desconocido')

        # Monto: Busca 'monto_factura' (nuevo loader), si falla busca 'monto' (viejo engine), si falla usa 0
        monto_val = meta.get('monto_factura', meta.get('monto', 0))

        # 3. Construcción del Título
        pdf.set_font('Helvetica', 'B', 10)
        title = f"Factura #{factura_id} | Emisor: {emisor_name}"
        
        # Limpieza de caracteres (Encoding Latin-1)
        try:
            title = str(title).encode('latin-1', 'replace').decode('latin-1')
        except:
            title = "Error de caracteres en titulo"

        # Header Box
        pdf.cell(pdf.epw, 8, title, fill=True, border=1, new_x="LMARGIN", new_y="NEXT")
        
        # Subtítulo (Deudor)
        pdf.set_font('Helvetica', '', 9)
        try:
            deudor_txt = f"Deudor: {deudor_name}".encode('latin-1', 'replace').decode('latin-1')
        except:
            deudor_txt = "Deudor: Error Encoding"
            
        pdf.cell(pdf.epw, 6, deudor_txt, border='LR', new_x="LMARGIN", new_y="NEXT")
        
        # 4. Evaluaciones (Iteramos sobre los resultados)
        results_list = item.get('results', [])
        for res in results_list:
            rule_name = res.get('rule_name', 'Regla')
            msg = res.get('msg', '')
            passed = res.get('passed', False)
            
            # Icono visual
            icon = "[OK]" if passed else "[X]"
            
            # Color texto
            if passed:
                pdf.set_text_color(0, 100, 0)
            else:
                pdf.set_text_color(200, 0, 0)
                
            # Imprimir línea de regla
            pdf.set_font('Courier', '', 8)
            line = f"  {icon} {rule_name}: {msg}"
            
            # Limpieza básica de caracteres
            try:
                line = line.encode('latin-1', 'replace').decode('latin-1')
            except:
                line = f"  {icon} {rule_name}: Error encoding msg"
            
            pdf.multi_cell(
                w=pdf.epw, 
                h=5, 
                text=line, 
                border='LR', 
                new_x="LMARGIN", 
                new_y="NEXT"
            )
        
        # Cerrar caja (Línea inferior)
        pdf.set_text_color(0, 0, 0)
        pdf.cell(pdf.epw, 1, "", border='T', new_x="LMARGIN", new_y="NEXT")