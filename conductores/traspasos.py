"""Valida los buses de apoyo sin crear otra salida ni duplicar pasajeros."""
from .models import Conductor, Salida, SituacionConductor


def validar_traspaso(salida, datos):
    if salida.estado_operativo == 'PROGRAMADO':
        raise ValueError('Primero finaliza la salida programada antes de registrar un traspaso.')
    motivo = datos.get('motivo', '').strip()
    lugar = datos.get('lugar', '').strip()
    if not (3 <= len(motivo) <= 300 and 3 <= len(lugar) <= 150):
        raise ValueError('Indica el motivo y el lugar del traspaso.')
    try:
        id_apoyo = int(datos.get('salida_apoyo') or 0)
        uno_manual = int(datos.get('conductor_uno_apoyo') or 0) if not id_apoyo else 0
        dos_manual = int(datos.get('conductor_dos_apoyo') or 0) if not id_apoyo else 0
    except (ValueError, TypeError) as error:
        raise ValueError('Selecciona una salida o dos conductores de apoyo válidos.') from error
    if id_apoyo:
        try:
            apoyo = Salida.objects.select_for_update().get(pk=id_apoyo, importacion__estado='VALIDADO')
        except Salida.DoesNotExist as error:
            raise ValueError('La salida de apoyo no existe.') from error
        if apoyo.pk == salida.pk or apoyo.anulado or apoyo.estado_operativo == 'CANCELADO' or apoyo.fecha != salida.fecha:
            raise ValueError('Selecciona otra salida válida de la misma fecha.')
        if (apoyo.origen.casefold(), apoyo.destino.casefold()) != (salida.origen.casefold(), salida.destino.casefold()):
            raise ValueError('El bus de apoyo debe corresponder a la misma ruta.')
        if any(s.original.get('traspaso', {}).get('salida') == id_apoyo
               for s in Salida.objects.filter(fecha=salida.fecha, estado_operativo='REALIZADO').exclude(pk=salida.pk)):
            raise ValueError('Esta salida de apoyo ya está vinculada a otro traspaso.')
        if apoyo.pasajes_vendidos not in (0, None) or (
            hasattr(apoyo, 'operacion') and apoyo.operacion.pasajeros.exists()):
            raise ValueError('El bus de apoyo tiene pasajeros propios. Revísalo por separado.')
        bus = apoyo.bus
        uno, dos = apoyo.conductor_uno_id, apoyo.conductor_dos_id
    else:
        from movil.programacion_manual import placas_disponibles, referencia_registrada
        bus = datos.get('bus_apoyo', '').strip()
        uno, dos = uno_manual, dos_manual
        bus = referencia_registrada(bus, placas_disponibles())
        if not bus or not Conductor.objects.filter(pk=uno).exists() or not Conductor.objects.filter(pk=dos).exists():
            raise ValueError('Selecciona un bus y dos conductores de apoyo registrados.')
    if not uno or not dos or len({uno, dos, salida.conductor_uno_id, salida.conductor_dos_id}) != 4:
        raise ValueError('Los cuatro conductores deben ser diferentes.')
    if bus.casefold() == salida.bus.casefold():
        raise ValueError('El bus de apoyo debe ser diferente del original.')
    if SituacionConductor.objects.filter(conductor_id__in=(uno, dos), activa=True,
                                        inicio__lte=salida.fecha, fin__gte=salida.fecha).exists():
        raise ValueError('Un conductor de apoyo tiene una situación registrada ese día.')
    return {'salida': id_apoyo or None, 'bus': bus, 'conductores': [uno, dos],
            'motivo': motivo, 'lugar': lugar}
