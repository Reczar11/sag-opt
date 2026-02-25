"""
core/report_generator.py
Generador de reportes PDF para el historiador SAG-OPT.
"""
import io
import os
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable, Image
from reportlab.lib.colors import HexColor

AZUL       = HexColor('#1e3a5f')
AZUL_CLARO = HexColor('#93c5fd')
GRIS       = HexColor('#475569')
BLANCO     = colors.white

VARIABLES_LABELS = {
    "feed_rate_th":       "Feed Rate",
    "water_flow_m3h":     "Agua",
    "mill_speed_pcs":     "RPM",
    "bearing_press_psi":  "Presion Cojinete",
    "power_draw_kw":      "Potencia",
    "pulp_density_pct":   "Densidad Pulpa",
    "charge_level_pct":   "Nivel de Carga",
    "p80_product_um":     "P80",
    "energy_kwh_t":       "Energia Especifica",
    "temp_trunnion_max":  "Temp Trunnion",
    "temp_pinion_max":    "Temp Pinon",
    "temp_gear_max":      "Temp Engrane",
    "temp_motor_max":     "Temp Motor",
    "vib_pinion_max_mms": "Vibracion Pinon",
    "vib_reducer_max_mms":"Vibracion Reductor",
    "vib_motor_max_mms":  "Vibracion Motor",
}

VARIABLES_UNITS = {
    "feed_rate_th":       "t/h",
    "water_flow_m3h":     "m3/h",
    "mill_speed_pcs":     "rpm",
    "bearing_press_psi":  "psi",
    "power_draw_kw":      "kW",
    "pulp_density_pct":   "%",
    "charge_level_pct":   "%",
    "p80_product_um":     "um",
    "energy_kwh_t":       "kWh/t",
    "temp_trunnion_max":  "C",
    "temp_pinion_max":    "C",
    "temp_gear_max":      "C",
    "temp_motor_max":     "C",
    "vib_pinion_max_mms": "mm/s",
    "vib_reducer_max_mms":"mm/s",
    "vib_motor_max_mms":  "mm/s",
}


def generar_reporte(datos, estadisticas, variables, desde, hasta, config=None):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(letter),
        rightMargin=0.5*inch, leftMargin=0.5*inch,
        topMargin=0.5*inch,   bottomMargin=0.5*inch,
    )

    titulo_style = ParagraphStyle(
        'titulo', fontSize=18, textColor=AZUL_CLARO,
        fontName='Helvetica-Bold', spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        'sub', fontSize=10, textColor=GRIS,
        fontName='Helvetica', spaceAfter=2,
    )
    sec_style = ParagraphStyle(
        'sec', fontSize=12, textColor=AZUL,
        fontName='Helvetica-Bold', spaceAfter=6,
    )
    footer_style = ParagraphStyle(
        'footer', fontSize=8, textColor=GRIS,
        fontName='Helvetica', alignment=1,
    )

    equipo  = config.get("_equipo",    "SAG Mill") if config else "SAG Mill"
    doc_ref = config.get("_documento", "")         if config else ""

    story = []
    logo_path = os.path.join(os.path.dirname(__file__), "..", "static", "logo.png")
    if os.path.exists(logo_path):
        story.append(Image(logo_path, width=1.5*inch, height=0.6*inch))
        story.append(Spacer(1, 6))
    story.append(Paragraph(equipo,   sub_style))
    story.append(Paragraph(doc_ref,  sub_style))
    story.append(HRFlowable(width="100%", thickness=1, color=AZUL, spaceAfter=8))
    info_data = [
        ['Periodo:', f"{desde} -> {hasta}"],
        ['Registros:', str(len(datos))],
        ['Variables:', ", ".join([VARIABLES_LABELS.get(v, v) for v in variables])],
        ['Generado:', datetime.now().strftime("%Y-%m-%d %H:%M:%S")],
    ]
    info_table = Table(info_data, colWidths=[1.2*inch, 8*inch])
    info_table.setStyle(TableStyle([
        ('FONTNAME',  (0,0), (0,-1), 'Helvetica-Bold'),
        ('FONTSIZE',  (0,0), (-1,-1), 9),
        ('TEXTCOLOR', (0,0), (0,-1), AZUL),
        ('TEXTCOLOR', (1,0), (1,-1), GRIS),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
    ]))
    story.append(info_table)
    story.append(Spacer(1, 12))

    story.append(Paragraph("Resumen Estadistico", sec_style))
    stat_headers = ['Variable', 'Unidad', 'Minimo', 'Promedio', 'Maximo', 'Registros']
    stat_rows = [stat_headers]
    for v in variables:
        s = estadisticas.get(v, {})
        stat_rows.append([
            VARIABLES_LABELS.get(v, v),
            VARIABLES_UNITS.get(v, ''),
            f"{s['min']:.2f}" if s.get('min') is not None else '-',
            f"{s['avg']:.2f}" if s.get('avg') is not None else '-',
            f"{s['max']:.2f}" if s.get('max') is not None else '-',
            str(s.get('n', '-')),
        ])

    col_widths = [2.5*inch, 0.8*inch, 1.2*inch, 1.2*inch, 1.2*inch, 1*inch]
    stat_table = Table(stat_rows, colWidths=col_widths)
    stat_table.setStyle(TableStyle([
        ('BACKGROUND',    (0,0), (-1,0), AZUL),
        ('TEXTCOLOR',     (0,0), (-1,0), BLANCO),
        ('FONTNAME',      (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE',      (0,0), (-1,-1), 9),
        ('ALIGN',         (2,0), (-1,-1), 'RIGHT'),
        ('ROWBACKGROUNDS',(0,1), (-1,-1), [HexColor('#f8fafc'), BLANCO]),
        ('GRID',          (0,0), (-1,-1), 0.5, HexColor('#e2e8f0')),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ('TOPPADDING',    (0,0), (-1,-1), 5),
    ]))
    story.append(stat_table)
    story.append(Spacer(1, 16))

    story.append(Paragraph("Ultimos Registros", sec_style))
    muestra = datos[-30:] if len(datos) > 30 else datos
    data_headers = ['Timestamp'] + [VARIABLES_LABELS.get(v, v) for v in variables]
    data_rows = [data_headers]
    for row in muestra:
        ts = row.get('timestamp', '')[:19].replace('T', ' ')
        vals = [ts] + [
            f"{row.get(v):.2f}" if row.get(v) is not None else '-'
            for v in variables
        ]
        data_rows.append(vals)

    n_vars = len(variables)
    ts_w   = 1.5*inch
    var_w  = (9.7*inch - ts_w) / n_vars if n_vars > 0 else 1.5*inch
    data_table = Table(data_rows, colWidths=[ts_w] + [var_w]*n_vars)
    data_table.setStyle(TableStyle([
        ('BACKGROUND',    (0,0), (-1,0), AZUL),
        ('TEXTCOLOR',     (0,0), (-1,0), BLANCO),
        ('FONTNAME',      (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE',      (0,0), (-1,-1), 8),
        ('ALIGN',         (1,0), (-1,-1), 'RIGHT'),
        ('ROWBACKGROUNDS',(0,1), (-1,-1), [HexColor('#f8fafc'), BLANCO]),
        ('GRID',          (0,0), (-1,-1), 0.5, HexColor('#e2e8f0')),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('TOPPADDING',    (0,0), (-1,-1), 4),
    ]))
    story.append(data_table)
    story.append(Spacer(1, 16))
    story.append(HRFlowable(width="100%", thickness=0.5, color=GRIS))
    story.append(Paragraph(
        f"SAG-OPT v1.0.0 · Reporte generado automaticamente · {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        footer_style,
    ))

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()
