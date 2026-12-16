"""Comparación sin efectos entre un PDF y los pasajeros de una salida."""
import hashlib
import json

from conductores.parser import normalizar
from django.utils import timezone


def pasajeros_actuales(op):
    return [
        {'id': p.pk, 'asiento': p.asiento, 'referencia': p.referencia,
         'nombre': p.nombre, 'documento': p.documento, 'estado': p.estado,
         'piso': p.piso, 'edad': p.edad, 'origen': p.origen,
         'destino': p.destino, 'punto': p.punto,
         'punto_desembarque': p.punto_desembarque}
        for p in op.pasajeros.order_by('asiento', 'pk')
    ] if op else []


def huella(pasajeros):
    datos = json.dumps(pasajeros, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(datos.encode('utf-8')).hexdigest()


def huella_cabecera(salida, manifiesto):
    """Detecta cambios del viaje o del archivo después de mostrar la previa."""
    datos = {
        'salida': salida.pk, 'fecha': str(salida.fecha), 'hora': str(salida.hora),
        'bus': salida.bus, 'origen': salida.origen, 'destino': salida.destino,
        'conductores': [salida.conductor_uno_id, salida.conductor_dos_id,
                        salida.nombre_uno, salida.nombre_dos],
        'capacidad': salida.comercial['capacidad'],
        'pdf': {k: str(manifiesto[k]) for k in
                ('bus', 'fecha', 'hora', 'origen', 'destino', 'conductores', 'capacidad')},
        'pasajeros': manifiesto['pasajeros'],
    }
    return huella(datos)


def cabecera_editable(op):
    s = op.salida
    return bool(s.original.get('origen_programacion') == 'MANUAL'
                and s.estado_operativo == 'PROGRAMADO'
                and not s.anulado and op.estado == 'PROGRAMADO'
                and s.fecha >= timezone.localdate())


def resolver_cabecera(op, manifiesto, decisiones, firma, actor):
    """Aplica selecciones auditadas a una salida manual o conserva la ficha."""
    from conductores.models import Conductor
    from .programacion_manual import editar, Problema

    salida = op.salida
    diferencias, _ = comparar(manifiesto, salida, [])
    if not diferencias:
        return manifiesto
    if not cabecera_editable(op):
        raise ValueError('Solo se pueden resolver diferencias de viajes manuales no iniciados y con fecha vigente.')
    if firma != huella_cabecera(salida, manifiesto):
        raise ValueError('El PDF o el viaje cambió desde la revisión. Sube el PDF nuevamente.')
    efectivo = dict(manifiesto)
    cambios = set()
    for diferencia in diferencias:
        campo = diferencia['campo']
        decision = decisiones.get(f'viaje_{campo}')
        if decision not in ('anterior', 'pdf'):
            raise ValueError(f'Elige qué conservar en {campo}.')
        if campo == 'capacidad':
            raise ValueError('La capacidad debe coincidir con la distribución del bus; corrígela antes de importar.')
        if decision == 'anterior':
            efectivo[campo if campo != 'placa' else 'bus'] = (
                [salida.conductor_uno.nombre if salida.conductor_uno_id else salida.nombre_uno,
                 salida.conductor_dos.nombre if salida.conductor_dos_id else salida.nombre_dos]
                if campo == 'conductores' else
                getattr(salida, 'bus' if campo == 'placa' else campo))
        else:
            cambios.add(campo)
    if cambios:
        conductores = [salida.conductor_uno_id, salida.conductor_dos_id]
        if 'conductores' in cambios:
            disponibles = list(Conductor.objects.all())
            conductores = []
            for nombre in manifiesto['conductores']:
                coincidencias = [c.pk for c in disponibles if
                    sorted(normalizar(c.nombre).split()) == sorted(normalizar(nombre).split())]
                if len(coincidencias) != 1:
                    raise ValueError(f'El conductor del PDF {nombre} no corresponde a una única ficha registrada.')
                conductores.append(coincidencias[0])
        datos = {
            'bus': efectivo['bus'], 'fecha': str(efectivo['fecha']),
            'hora': str(efectivo['hora']), 'origen': efectivo['origen'],
            'destino': efectivo['destino'],
            'conductor_uno': conductores[0], 'conductor_dos': conductores[1],
        }
        try:
            editar(datos, salida.pk, actor)
        except Problema as exc:
            raise ValueError(exc.mensaje) from exc
        salida.refresh_from_db()
    restantes, _ = comparar(efectivo, salida, [])
    if restantes:
        raise ValueError('No se pudieron conciliar los datos del viaje con las decisiones elegidas.')
    return efectivo


def comparar(manifiesto, salida, anteriores):
    conductores = [
        salida.conductor_uno.nombre if salida.conductor_uno_id else salida.nombre_uno,
        salida.conductor_dos.nombre if salida.conductor_dos_id else salida.nombre_dos,
    ]
    campos = (
        ('placa', salida.bus, manifiesto['bus']),
        ('fecha', salida.fecha.isoformat(), manifiesto['fecha'].isoformat()),
        ('hora', salida.hora.strftime('%H:%M'), manifiesto['hora'].strftime('%H:%M')),
        ('origen', salida.origen, manifiesto['origen']),
        ('destino', salida.destino, manifiesto['destino']),
        ('conductores', ' / '.join(conductores), ' / '.join(manifiesto['conductores'])),
    )
    capacidad = salida.comercial.get('capacidad') if hasattr(salida, 'comercial') else None
    if capacidad is not None:
        campos += (('capacidad', str(capacidad), str(manifiesto['capacidad'])),)
    diferencias = []
    for campo, anterior, nuevo in campos:
        igual = (sorted(sorted(normalizar(nombre).split()) for nombre in conductores)
                 == sorted(sorted(normalizar(nombre).split()) for nombre in manifiesto['conductores'])
                 if campo == 'conductores' else normalizar(anterior) == normalizar(nuevo))
        if not igual:
            diferencias.append({'campo': campo, 'anterior': anterior, 'nuevo': nuevo})
    antiguos = {p['asiento']: p for p in anteriores}
    nuevos = {p['asiento']: p for p in manifiesto['pasajeros']}
    comparacion = [
        {'asiento': asiento, 'anterior': antiguos.get(asiento), 'nuevo': nuevos.get(asiento)}
        for asiento in sorted(antiguos.keys() | nuevos.keys())
        if not antiguos.get(asiento) or not nuevos.get(asiento)
        or any(str(antiguos[asiento][k]) != str(nuevos[asiento][k])
               for k in ('referencia', 'nombre', 'documento', 'edad'))
        or bool(nuevos[asiento]['nota'] and not any(
            normalizar(antiguos[asiento][campo]) in normalizar(nuevos[asiento]['nota'])
            for campo in ('punto', 'punto_desembarque') if antiguos[asiento][campo]))
        or bool(not nuevos[asiento]['nota'] and (
            antiguos[asiento]['punto'] != antiguos[asiento]['origen']
            or antiguos[asiento]['punto_desembarque'] != antiguos[asiento]['destino']))
    ]
    return diferencias, comparacion


def aplicar(op, manifiesto, decisiones, huella_esperada, correcciones, actor, archivo):
    """Apply exactly the choices reviewed against an unchanged passenger list."""
    from .manifiesto_pdf import filas_para_importar
    from .models import Auditoria
    from .pasajeros_excel import asientos_distribucion

    anteriores = pasajeros_actuales(op)
    if huella(anteriores) != huella_esperada:
        raise ValueError('La lista de pasajeros cambió desde la revisión. Sube el PDF nuevamente.')
    config = op.distribucion_asientos
    if not config.get('confirmada'):
        raise ValueError('Confirma primero la distribución del bus y vuelve a revisar el PDF.')
    asientos = sum(int(config.get(k, 0)) for k in ('piso1', 'piso2'))
    if asientos != manifiesto['capacidad']:
        raise ValueError(f'La distribución confirmada tiene {asientos} asientos, pero el PDF indica '
                         f'{manifiesto["capacidad"]}. Usa un PDF con la capacidad correcta.')
    diferencias_viaje, diferencias = comparar(manifiesto, op.salida, anteriores)
    if diferencias_viaje:
        raise ValueError('El PDF no coincide con la programación. Corrige el viaje desde Editar programación y vuelve a revisarlo.')
    permitidos = set(asientos_distribucion(config))
    # En asientos conservados (o no conflictivos con ficha previa) la nota
    # ilegible del PDF no se usa: se conserva la registrada y no se exige
    # corrección. Solo los pasajeros nuevos la necesitan (filas_para_importar).
    correcciones_efectivas = dict(correcciones)
    anteriores_por_asiento = {p['asiento']: p for p in anteriores}
    conflictivos = {fila['asiento'] for fila in diferencias if fila['anterior']}
    pdf_por_asiento = {p['asiento']: p for p in manifiesto['pasajeros']}
    for asiento, viejo in anteriores_por_asiento.items():
        decision = decisiones.get(f'decision_{asiento}') if asiento in conflictivos else 'anterior'
        pdf = pdf_por_asiento.get(asiento)
        if decision == 'anterior' and pdf and '\ufffd' in pdf['nota']:
            if viejo['punto_desembarque'] and viejo['punto_desembarque'] != viejo['destino']:
                texto = f"baja en {viejo['punto_desembarque']}"
            elif viejo['punto']:
                texto = f"sube en {viejo['punto']}"
            else:
                texto = f"sube en {viejo['origen']}"
            correcciones_efectivas[str(asiento)] = texto
    nuevas = {f['asiento']: f for f in filas_para_importar(manifiesto, config, correcciones_efectivas)}
    anteriores_por_asiento = {p['asiento']: p for p in anteriores}
    conflictivos = {fila['asiento'] for fila in diferencias if fila['anterior']}
    finales = {}
    for asiento in sorted(set(anteriores_por_asiento) | set(nuevas)):
        viejo, nuevo = anteriores_por_asiento.get(asiento), nuevas.get(asiento)
        decision = decisiones.get(f'decision_{asiento}') if asiento in conflictivos else (
            'anterior' if viejo else 'pdf')
        if asiento in conflictivos and decision not in ('anterior', 'pdf', 'manual', 'descartar'):
            raise ValueError(f'Elige qué conservar en el asiento {asiento}.')
        if decision == 'anterior' and not viejo or decision == 'pdf' and not nuevo:
            raise ValueError(f'La selección del asiento {asiento} no corresponde al PDF.')
        if decision == 'descartar':
            continue
        if decision == 'anterior':
            elegido = {k: viejo[k] for k in ('referencia', 'nombre', 'documento', 'edad',
                'piso', 'asiento', 'origen', 'destino', 'punto', 'punto_desembarque')}
        else:
            elegido = dict(nuevo or {k: viejo[k] for k in ('referencia', 'nombre',
                'documento', 'edad', 'piso', 'asiento', 'origen', 'destino',
                'punto', 'punto_desembarque')})
            if decision == 'manual':
                for campo in ('referencia', 'nombre', 'documento'):
                    elegido[campo] = decisiones.get(f'manual_{campo}_{asiento}', '').strip()
                    if not elegido[campo]:
                        raise ValueError(f'Completa {campo} en el asiento {asiento}.')
        if (elegido['piso'], asiento) not in permitidos:
            raise ValueError(f'El asiento {asiento} no corresponde a la distribución.')
        elegido['punto'] = elegido['punto'] or elegido['origen']
        elegido['punto_desembarque'] = elegido['punto_desembarque'] or elegido['destino']
        finales[asiento] = elegido
    refs = [fila['referencia'] for fila in finales.values()]
    if len(refs) != len(set(refs)):
        raise ValueError('Dos asientos tienen el mismo boleto; corrige las decisiones.')
    finales_por_ref = {p['referencia']: p for p in finales.values()}
    for anterior in anteriores:
        final = finales_por_ref.get(anterior['referencia'])
        if anterior['estado'] != 'PENDIENTE' and (
            not final or any(anterior[k] != final[k] for k in (
                'asiento', 'piso', 'nombre', 'documento', 'referencia',
                'edad', 'origen', 'destino', 'punto', 'punto_desembarque'))):
            raise ValueError(f'El pasajero del asiento {anterior["asiento"]} ya fue verificado. No puede descartarse ni modificarse.')
    actuales = {p.referencia: p for p in op.pasajeros.select_for_update()}
    for referencia, pasajero in actuales.items():
        if referencia not in finales_por_ref:
            pasajero.delete()
    nuevos = actualizados = 0
    for referencia, datos in finales_por_ref.items():
        existente = actuales.get(referencia)
        if existente:
            cambios = {k: v for k, v in datos.items() if getattr(existente, k) != v}
            if cambios:
                for k, v in cambios.items():
                    setattr(existente, k, v)
                existente.full_clean()
                existente.save(update_fields=list(cambios))
                actualizados += 1
        else:
            from .models import Pasajero
            pasajero = Pasajero(operacion=op, **datos)
            pasajero.full_clean()
            pasajero.save()
            nuevos += 1
    Auditoria.objects.create(actor=actor, accion='pdf_pasajeros_revision',
        detalle={'viaje': op.pk, 'archivo': archivo,
                 'decisiones': {k: v for k, v in decisiones.items() if k.startswith('decision_')},
                 'nuevos': nuevos, 'actualizados': actualizados})
    return nuevos, actualizados
