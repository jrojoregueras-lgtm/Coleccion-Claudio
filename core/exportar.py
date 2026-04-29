"""
Exportación de la colección a Excel (.xlsx) y PDF básico.
"""
import os
from typing import List, Dict
from datetime import datetime


def exportar_excel(botellas: List[Dict], destino_path: str) -> str:
    """
    Exporta la colección a Excel. Usa openpyxl.
    Devuelve la ruta del archivo creado.
    """
    try:
        import openpyxl
        from openpyxl.styles import (Font, PatternFill, Alignment,
                                      Border, Side, GradientFill)
        from openpyxl.utils import get_column_letter
    except ImportError:
        raise ImportError("Instala openpyxl: pip install openpyxl")

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Colección Botellitas"

    # Estilos
    header_fill   = PatternFill("solid", fgColor="1a1a2e")
    header_font   = Font(color="FFFFFF", bold=True, size=11)
    acento_fill   = PatternFill("solid", fgColor="e94560")
    alt_fill      = PatternFill("solid", fgColor="F0F4F8")
    borde_fino    = Border(
        left=Side(style='thin', color='D0D8E8'),
        right=Side(style='thin', color='D0D8E8'),
        top=Side(style='thin', color='D0D8E8'),
        bottom=Side(style='thin', color='D0D8E8'),
    )
    center = Alignment(horizontal='center', vertical='center', wrap_text=True)
    left   = Alignment(horizontal='left',   vertical='center', wrap_text=True)

    # Cabecera del documento
    ws.merge_cells('A1:L1')
    ws['A1'] = f"🍾 Colección Botellitas — {datetime.now().strftime('%d/%m/%Y %H:%M')}"
    ws['A1'].font      = Font(bold=True, size=14, color="1a1a2e")
    ws['A1'].alignment = center
    ws['A1'].fill      = PatternFill("solid", fgColor="E8EDF5")

    ws.merge_cells('A2:L2')
    ws['A2'] = f"Total: {len(botellas)} botella(s)"
    ws['A2'].font      = Font(size=10, color="555566")
    ws['A2'].alignment = center

    # Cabeceras de columnas
    COLUMNAS = [
        ("Marca", 28), ("Destilería", 22), ("País", 14),
        ("Tipo licor", 16), ("Tipo envase", 16), ("Graduación %", 12),
        ("Precio €", 10), ("Fecha compra", 14), ("Descripción", 35),
        ("Notas", 25), ("Con foto", 9), ("UUID", 36),
    ]
    CAMPOS = [
        "marca", "destileria", "pais", "tipo_licor", "tipo_envase",
        "graduacion", "precio", "fecha_compra", "descripcion",
        "notas", "_con_foto", "uuid",
    ]

    fila_cab = 3
    for col_idx, (nombre, ancho) in enumerate(COLUMNAS, 1):
        cell = ws.cell(row=fila_cab, column=col_idx, value=nombre)
        cell.font      = header_font
        cell.fill      = header_fill
        cell.alignment = center
        cell.border    = borde_fino
        ws.column_dimensions[get_column_letter(col_idx)].width = ancho

    ws.row_dimensions[fila_cab].height = 22

    # Datos
    for i, b in enumerate(botellas):
        fila = fila_cab + 1 + i
        fill = alt_fill if i % 2 == 0 else PatternFill("solid", fgColor="FFFFFF")

        valores = []
        for campo in CAMPOS:
            if campo == "_con_foto":
                valores.append("✔" if b.get("foto_path") and
                               os.path.exists(b.get("foto_path","")) else "")
            elif campo == "graduacion":
                v = b.get(campo)
                valores.append(float(v) if v else "")
            elif campo == "precio":
                v = b.get(campo)
                valores.append(float(v) if v else "")
            else:
                valores.append(b.get(campo) or "")

        for col_idx, valor in enumerate(valores, 1):
            cell = ws.cell(row=fila, column=col_idx, value=valor)
            cell.fill      = fill
            cell.border    = borde_fino
            cell.alignment = left
            cell.font      = Font(size=10)

        ws.row_dimensions[fila].height = 18

    # Hoja resumen
    ws2 = wb.create_sheet("Resumen")
    from collections import Counter

    def top_campo(campo, n=10):
        return Counter(b.get(campo) for b in botellas
                       if b.get(campo)).most_common(n)

    ws2['A1'] = "📊 Resumen de la colección"
    ws2['A1'].font = Font(bold=True, size=13)
    ws2['A2'] = f"Total botellas: {len(botellas)}"

    grads = [b['graduacion'] for b in botellas if b.get('graduacion')]
    precios = [b['precio'] for b in botellas if b.get('precio')]

    ws2['A3'] = f"Graduación media: {sum(grads)/len(grads):.1f}%" if grads else "Graduación media: —"
    ws2['A4'] = f"Precio medio: {sum(precios)/len(precios):.2f}€" if precios else "Precio medio: —"
    ws2['A5'] = f"Valor total: {sum(precios):.2f}€" if precios else "Valor total: —"

    fila = 7
    for titulo, campo in [("Top tipos de licor", "tipo_licor"),
                            ("Top países", "pais"),
                            ("Top destilerías", "destileria")]:
        ws2.cell(row=fila, column=1, value=titulo).font = Font(bold=True)
        fila += 1
        for nombre, cnt in top_campo(campo):
            ws2.cell(row=fila, column=1, value=nombre)
            ws2.cell(row=fila, column=2, value=cnt)
            fila += 1
        fila += 1

    # Autofit columnas hoja resumen
    for col in ws2.columns:
        max_len = max((len(str(c.value or "")) for c in col), default=0)
        ws2.column_dimensions[get_column_letter(col[0].column)].width = min(max_len + 4, 50)

    # Fijar primera fila de cabeceras
    ws.freeze_panes = ws.cell(row=fila_cab + 1, column=1)

    wb.save(destino_path)
    return destino_path
