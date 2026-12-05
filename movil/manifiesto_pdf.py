"""Lectura estricta de manifiestos PDF impresos por Transportes El Cumbe."""
import re
from datetime import date, time
from io import BytesIO

import pdfplumber
from conductores.parser import normalizar


FILA = re.compile(
    r'^\s*(\d{1,3})\s+(.+?)\s+(\d{8,12})\s+(PERU|PERUANA)\s+'
    r'(\d{1,3})\s+(\S+)\s+S/\s*(\d+(?:[.,]\d{1,2})?)(?:\s+(.*))?$',
    re.IGNORECASE,
)
CABECERA = re.compile(
    r'\b([A-Z0-9]{2,5}-[A-Z0-9]{1,7})\b.*?\b(\d{4}-\d{2}-\d{2})\s+'
    r'(\d{2}:\d{2}(?::\d{2})?)\b'
)


def leer_manifiesto_pdf(archivo):
    if not archivo.name.lower().endswith('.pdf') or archivo.size > 4_000_000:
        raise ValueError('Seleccione un manifiesto PDF de hasta 4 MB.')
    archivo.seek(0)
    contenido = archivo.read()
    if not contenido.startswith(b'%PDF-'):
        raise ValueError('El archivo no es un PDF válido.')
    try:
        with pdfplumber.open(BytesIO(contenido)) as pdf:
            if not 1 <= len(pdf.pages) <= 12:
                raise ValueError('El manifiesto debe tener entre 1 y 12 páginas.')
            paginas = [pagina.extract_text() or '' for pagina in pdf.pages]
    except Exception as exc:
        if isinstance(exc, ValueError):
            raise
        raise ValueError('No se pudo leer el PDF. Verifique que no esté dañado o protegido.') from exc
    lineas = [linea.strip() for pagina in paginas for linea in pagina.splitlines()]
    inicio = next((i for i, linea in enumerate(lineas) if CABECERA.search(linea)), None)
    if inicio is None or inicio + 4 >= len(lineas):
        raise ValueError('Faltan fecha, hora o placa en la cabecera del manifiesto.')
    match = CABECERA.search(lineas[inicio])
    try:
        fecha, hora = date.fromisoformat(match[2]), time.fromisoformat(match[3])
    except ValueError as exc:
        raise ValueError('La fecha u hora del manifiesto no es válida.') from exc
    ruta = lineas[inicio + 1].split()
    if len(ruta) != 2:
        raise ValueError('No se pudieron identificar origen y destino del manifiesto.')
    conductores = []
    for linea in lineas[inicio + 2:inicio + 5]:
        licencia = re.match(r'^(.+?)\s+[A-Z]\d{7,12}$', linea)
        if licencia:
            conductores.append(licencia[1].strip())
    if len(conductores) != 2:
        raise ValueError('No se pudieron identificar ambos conductores del manifiesto.')
    capacidad = next((int(m[1]) for linea in lineas[inicio + 4:inicio + 8]
                      if (m := re.search(r'\b(\d{1,3})$', linea)) and int(m[1]) >= 10), None)
    if capacidad is None or capacidad > 200:
        raise ValueError('Falta la capacidad del bus en el manifiesto.')
    pasajeros = []
    for linea in lineas:
        fila = FILA.match(linea)
        if fila:
            asiento, nombre, documento, _, edad, boleto, _, nota = fila.groups()
            if '\ufffd' in nombre or '\ufffd' in documento or '\ufffd' in boleto:
                raise ValueError('Hay datos ilegibles de un pasajero; no se puede importar el PDF.')
            pasajeros.append({
                'asiento': int(asiento), 'nombre': nombre.strip(),
                'documento': documento, 'edad': int(edad), 'referencia': boleto,
                'nota': (nota or '').strip(),
            })
        elif re.match(r'^\d{1,3}\s+.+\s+S/\s*\d+', linea):
            raise ValueError('Hay una fila de pasajero que no se pudo leer: revise el PDF.')
    if not pasajeros:
        raise ValueError('El manifiesto no contiene pasajeros reconocibles.')
    asientos = [p['asiento'] for p in pasajeros]
    if min(asientos) < 1 or max(asientos) > capacidad or len(asientos) != len(set(asientos)):
        raise ValueError('Hay un asiento duplicado o fuera de la capacidad del bus.')
    if len({p['referencia'] for p in pasajeros}) != len(pasajeros):
        raise ValueError('Hay boletos duplicados en el manifiesto.')
    declarados = next((int(m[1]) for linea in lineas[inicio + 4:inicio + 8]
                       if (m := re.match(r'^(\d{1,3})\s+\d{1,3}$', linea))), None)
    if declarados is not None and declarados != len(pasajeros):
        raise ValueError('El número de pasajeros no coincide con el total del manifiesto.')
    return {
        'bus': match[1], 'fecha': fecha, 'hora': hora,
        'origen': ruta[0], 'destino': ruta[1], 'conductores': conductores,
        'capacidad': capacidad, 'ocupados': len(pasajeros),
        'vacios': sorted(set(range(1, capacidad + 1)) - set(asientos)),
        'pasajeros': pasajeros,
        'advertencias': [p['asiento'] for p in pasajeros if '\ufffd' in p['nota']],
    }


def comparar_manifiesto(manifiesto, salida):
    for campo, esperado in (
        ('placa', salida.bus), ('fecha', salida.fecha), ('hora', salida.hora),
        ('origen', salida.origen), ('destino', salida.destino),
    ):
        actual = manifiesto['bus' if campo == 'placa' else campo]
        if (normalizar(actual) != normalizar(esperado)
                if campo in ('placa', 'origen', 'destino') else actual != esperado):
            raise ValueError(f'El {campo} del PDF no coincide con el viaje seleccionado.')

    def tokens(nombre):
        return sorted(normalizar(nombre).split())

    esperados = [salida.conductor_uno.nombre if salida.conductor_uno_id else salida.nombre_uno,
                 salida.conductor_dos.nombre if salida.conductor_dos_id else salida.nombre_dos]
    if sorted(map(tokens, manifiesto['conductores'])) != sorted(map(tokens, esperados)):
        raise ValueError('Los conductores del PDF no coinciden con el viaje seleccionado.')


def filas_para_importar(manifiesto, config, correcciones):
    from .pasajeros_excel import asientos_distribucion

    permitidos = asientos_distribucion(config)
    resultado = []
    for p in manifiesto['pasajeros']:
        piso = next((piso for piso, numero in permitidos if numero == p['asiento']), None)
        if piso is None or sum(numero == p['asiento'] for _, numero in permitidos) != 1:
            raise ValueError('No se puede ubicar un asiento del PDF en la distribución confirmada.')
        nota = p['nota']
        if '\ufffd' in nota:
            nota = correcciones.get(str(p['asiento']), '').strip()
            if not nota or '\ufffd' in nota or len(nota) > 150:
                raise ValueError(f'Corrija la observación ilegible del asiento {p["asiento"]}.')
        tipo = re.match(r'^(\w+)\s+(?:(?:en|de)\s+)?(.+)$', nota, re.IGNORECASE)
        if nota and (not tipo or normalizar(tipo[1]) not in ('SUBE', 'BAJA')):
            raise ValueError(f'Revise la observación del asiento {p["asiento"]}: no indica subida o bajada.')
        dato = tipo[2].strip() if tipo else ''
        resultado.append({
            'referencia': p['referencia'], 'nombre': p['nombre'],
            'documento': p['documento'], 'edad': p['edad'], 'piso': piso,
            'asiento': p['asiento'], 'origen': manifiesto['origen'],
            'destino': manifiesto['destino'],
            'punto': dato if tipo and normalizar(tipo[1]) == 'SUBE' else '',
            'punto_desembarque': dato if tipo and normalizar(tipo[1]) == 'BAJA' else '',
        })
    return resultado
