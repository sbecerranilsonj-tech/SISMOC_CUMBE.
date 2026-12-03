from io import BytesIO

from django.http import HttpResponse
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


HEADERS = (
    'Fecha', 'Fecha valuta', 'Descripción operación', 'Monto', 'Saldo',
    'Sucursal - agencia', 'Operación - Número', 'Operación - Hora',
    'Usuario', 'UTC', 'Referencia',
)


def texto_seguro(valor):
    return "'" + valor if isinstance(valor, str) and valor.startswith(('=', '+', '-', '@')) else valor


def exportar_control(estado, movimientos):
    libro = Workbook()
    hoja = libro.active
    hoja.title = 'Control bancario'
    for numero, (etiqueta, valor) in enumerate((
        ('Cuenta', estado.cuenta), ('Moneda', 'Soles' if estado.moneda.upper() == 'SOLES' else estado.moneda),
        ('Tipo de Cuenta', ''),
    ), 1):
        hoja.cell(numero, 1, etiqueta).fill = PatternFill('solid', fgColor='FFDEB0')
        hoja.cell(numero, 1).font = Font(bold=True)
        hoja.cell(numero, 2, texto_seguro(valor))
    for columna, nombre in enumerate(HEADERS, 1):
        celda = hoja.cell(5, columna, nombre)
        celda.fill = PatternFill('solid', fgColor='06429A')
        celda.font = Font(color='FFFFFF', bold=True)
        celda.alignment = Alignment(vertical='center')
    hoja.row_dimensions[5].height = 30
    saldo = estado.saldo_inicial
    for movimiento in movimientos:
        saldo += movimiento.abono - movimiento.cargo
        fila = hoja.max_row + 1
        valores = (
            movimiento.fecha, movimiento.fecha_valor, texto_seguro(movimiento.descripcion),
            movimiento.abono if movimiento.abono else -movimiento.cargo, saldo,
            None, None, None, None, None, None,
        )
        for columna, valor in enumerate(valores, 1):
            celda = hoja.cell(fila, columna, valor)
            celda.fill = PatternFill('solid', fgColor='F2F2F9' if fila % 2 == 0 else 'FFFFFF')
            if columna in (1, 2):
                celda.number_format = 'dd/mm/yyyy'
            if columna in (4, 5):
                celda.number_format = '#,##0.00;[Red]-#,##0.00'
    for columna, ancho in enumerate((16, 17, 42, 17, 19, 23, 22, 20, 20, 12, 25), 1):
        hoja.column_dimensions[get_column_letter(columna)].width = ancho
    hoja.auto_filter.ref = f'A5:K{max(5, hoja.max_row)}'
    hoja.freeze_panes = 'A6'
    salida = BytesIO()
    libro.save(salida)
    respuesta = HttpResponse(salida.getvalue(), content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    respuesta['Content-Disposition'] = f'attachment; filename="control-bancario-{estado.inicio:%Y-%m}-{estado.pk}.xlsx"'
    respuesta['Cache-Control'] = 'no-store'
    return respuesta
