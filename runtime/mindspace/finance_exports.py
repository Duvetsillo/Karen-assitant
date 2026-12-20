"""Small aggregate-only exports for the authorized synthetic comparison."""
import csv
from decimal import Decimal
from io import BytesIO, StringIO
from xml.etree.ElementTree import Element, SubElement, tostring
from zipfile import ZipFile, ZIP_DEFLATED

from .finance_demo import reconcile, synthetic_task

XLSX_TYPE = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'


def comparison(project, output_format):
    if not synthetic_task(project) or any(task['state'] != 'complete' for task in project['tasks']):
        raise PermissionError('Synthetic report unavailable')
    report = reconcile(project['events'][0]['at'])
    previous, current = map(Decimal, report['net'])
    rows = [('Período', 'Moneda', 'Neto'), (report['months'][0], 'DOP', previous),
            (report['months'][1], 'DOP', current), ('Variación', 'DOP', current - previous)]
    caption = 'Comparación mensual de gastos · Datos sintéticos · Cobertura parcial'
    if output_format == 'csv':
        output = StringIO(newline='')
        writer = csv.writer(output)
        writer.writerow([caption])
        writer.writerows(rows)
        return output.getvalue().encode('utf-8-sig'), 'text/csv; charset=utf-8'
    if output_format == 'md':
        lines = ['# ' + caption, '', '| Período | Moneda | Neto |', '| --- | --- | ---: |']
        lines += ['| ' + ' | '.join(map(str, row)) + ' |' for row in rows[1:]]
        return ('\n'.join(lines) + '\n').encode(), 'text/markdown; charset=utf-8'
    if output_format == 'xlsx':
        return xlsx([*rows, (caption,)]), XLSX_TYPE
    if output_format == 'pdf':
        return pdf(rows, caption), 'application/pdf'
    raise ValueError('Unsupported export format')


def xlsx(rows):
    spreadsheet = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    relationships = 'http://schemas.openxmlformats.org/package/2006/relationships'
    office = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    sheet = Element('worksheet', xmlns=spreadsheet)
    sheet_data = SubElement(sheet, 'sheetData')
    for index, values in enumerate(rows, 1):
        row = SubElement(sheet_data, 'row', r=str(index))
        for column, value in enumerate(values):
            cell = SubElement(row, 'c', r=chr(65 + column) + str(index))
            if isinstance(value, Decimal):
                SubElement(cell, 'v').text = str(value)
            else:
                cell.set('t', 'inlineStr')
                SubElement(SubElement(cell, 'is'), 't').text = value
    workbook = Element('workbook', {'xmlns': spreadsheet, 'xmlns:r': office})
    SubElement(SubElement(workbook, 'sheets'), 'sheet', {'name': 'Comparación', 'sheetId': '1', 'r:id': 'rId1'})
    content = Element('Types', xmlns='http://schemas.openxmlformats.org/package/2006/content-types')
    SubElement(content, 'Default', Extension='rels', ContentType='application/vnd.openxmlformats-package.relationships+xml')
    SubElement(content, 'Default', Extension='xml', ContentType='application/xml')
    for part, kind in [('xl/workbook.xml', 'sheet.main'), ('xl/worksheets/sheet1.xml', 'worksheet')]:
        SubElement(content, 'Override', PartName='/' + part,
                   ContentType='application/vnd.openxmlformats-officedocument.spreadsheetml.' + kind + '+xml')
    output = BytesIO()
    with ZipFile(output, 'w', ZIP_DEFLATED) as files:
        for name, kind, target in [('_rels/.rels', 'officeDocument', 'xl/workbook.xml'),
                                   ('xl/_rels/workbook.xml.rels', 'worksheet', 'worksheets/sheet1.xml')]:
            relation = Element('Relationships', xmlns=relationships)
            SubElement(relation, 'Relationship', Id='rId1', Type=office + '/' + kind, Target=target)
            files.writestr(name, tostring(relation, encoding='utf-8'))
        files.writestr('[Content_Types].xml', tostring(content, encoding='utf-8'))
        files.writestr('xl/workbook.xml', tostring(workbook, encoding='utf-8'))
        files.writestr('xl/worksheets/sheet1.xml', tostring(sheet, encoding='utf-8'))
    return output.getvalue()


def pdf(rows, caption):
    # Pillow is optional. Keep the report a single, fixed-size page.
    from PIL import Image, ImageDraw, ImageFont

    canvas = Image.new('RGB', (1000, 540), '#f7f4ee')
    draw = ImageDraw.Draw(canvas)
    heading = ImageFont.load_default(size=26)
    body = ImageFont.load_default(size=22)
    draw.text((50, 44), caption, fill='#222a34', font=heading)
    for index, row in enumerate(rows):
        y = 125 + index * 62
        if index % 2 == 0:
            draw.rectangle((50, y - 10, 950, y + 35), fill='#e9e4db')
        for x, value in zip((70, 430, 670), row, strict=True):
            draw.text((x, y), str(value), fill='#222a34', font=body)
    data = BytesIO()
    canvas.save(data, format='PDF', resolution=110, title='Comparación sintética de gastos')
    return data.getvalue()
