import base64
from datetime import timedelta, date
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.core.exceptions import ValidationError,ObjectDoesNotExist
from django.http import HttpResponseForbidden
from django.shortcuts import render,redirect
from django.utils import timezone
from .models import Perfil,Operacion
from .views import VENTAS,Problema
from .gestion import gestionar

@login_required
def ventas(request):
    if request.user.rol not in VENTAS or request.user.rol == 'CONTADORA':
        return HttpResponseForbidden('Esta sección corresponde a Ventas / Boletería.')
    if request.method=='POST':
        try:
            with transaction.atomic():
                perfil,_=Perfil.objects.get_or_create(usuario=request.user)
                accion=request.POST.get('accion')
                datos=dict(request.POST.items())
                if accion=='descartar_comparacion':
                    from .revision_itinerario import descartar
                    descartar(request.session)
                    return redirect('/movil/ventas/')
                elif accion=='descartar_discordancias':
                    request.session.pop('discordancias_itinerario',None)
                    return redirect('/movil/ventas/')
                elif accion=='validar_comparacion':
                    from .revision_itinerario import validar
                    actualizadas,nuevas=validar(request.session,request.POST,request.user)
                    messages.success(request,f'{actualizadas} salidas actualizadas; {nuevas} nuevas. Revisión validada.')
                    return redirect('/movil/ventas/')
                elif accion=='importar_itinerario':
                    request.session.pop('comparacion_itinerario',None)
                    request.session.pop('discordancias_itinerario',None)
                    from .revision_itinerario import descartar
                    descartar(request.session)
                    archivo=request.FILES.get('archivo')
                    if not archivo or archivo.size>6_000_000:raise Problema('Seleccione un Excel de hasta 6 MB.')
                    contenido=archivo.read()
                    from django.core.files.base import ContentFile
                    from conductores.parser import extraer
                    from .comparacion_itinerarios import comparar_filas
                    filas,errores=extraer(ContentFile(contenido,name=archivo.name))
                    if errores or not filas:raise Problema('Reporte inválido: '+'; '.join(map(str,errores[:5])))
                    if len(filas)>10000:raise Problema('Máximo 10000 filas por archivo.')
                    from conductores.services import buscar_conductor
                    discordancias=[]
                    sin_ficha={}
                    for fila in filas:
                        if fila.get('anulado'):continue
                        for campo in ('nombre_uno','nombre_dos'):
                            nombre=fila.get(campo) or ''
                            if nombre and not buscar_conductor(nombre):
                                sin_ficha.setdefault(nombre,[]).append({'fila':fila['fila'],'fecha':str(fila['fecha']),'hora':str(fila['hora']),'recorrido':f"{fila['origen']} → {fila['destino']}"})
                    for nombre,fs in sorted(sin_ficha.items()):
                        discordancias.append({'titulo':f'Conductor no identificado: {nombre}','detalle':'Vincule o cree su ficha en Control de conductores y vuelva a subir el archivo.','filas':fs})
                    comparacion=comparar_filas(filas)
                    por_clave={}
                    for fila in filas:
                        por_clave.setdefault(fila['clave'],[]).append(fila)
                    for duplicadas in por_clave.values():
                        if len(duplicadas)>1:
                            discordancias.append({'titulo':'Salida repetida dentro del archivo','detalle':'La misma fecha, hora, bus y recorrido aparece más de una vez en el Excel. Corrija el archivo de origen.','filas':[{'fila':f['fila'],'fecha':str(f['fecha']),'hora':str(f['hora']),'recorrido':f"{f['origen']} → {f['destino']} · {f['bus']}"} for f in duplicadas]})
                    por_viaje={}
                    for fila in filas:
                        if fila.get('anulado'):continue
                        c1,c2=buscar_conductor(fila['nombre_uno']),buscar_conductor(fila['nombre_dos'])
                        if c1 and c2 and c1.pk!=c2.pk:
                            from conductores.parser import normalizar as _norm
                            clave_viaje=(fila['fecha'],_norm(fila['origen']),_norm(fila['destino']),c1.pk,c2.pk)
                            por_viaje.setdefault(clave_viaje,[]).append(fila)
                    for grupo in por_viaje.values():
                        if len(grupo)>1 and len({f['clave'] for f in grupo})>1:
                            discordancias.append({'titulo':'Viajes parecidos dentro del mismo archivo','detalle':'Misma fecha, recorrido y conductores con distinto bus u hora. Revise cuál es el viaje correcto para evitar duplicados.','filas':[{'fila':f['fila'],'fecha':str(f['fecha']),'hora':str(f['hora']),'recorrido':f"{f['origen']} → {f['destino']} · {f['bus']}"} for f in grupo]})
                    for fila,comp in zip(filas,comparacion):
                        if fila.get('anulado'):continue
                        if fila.get('nombre_uno') and fila.get('nombre_uno')==fila.get('nombre_dos'):
                            discordancias.append({'titulo':'El mismo conductor figura en ambos puestos','detalle':'Ambos puestos deben ser conductores registrados y distintos.','filas':[{'fila':fila['fila'],'fecha':str(fila['fecha']),'hora':str(fila['hora']),'recorrido':f"{fila['origen']} → {fila['destino']}"}]})
                        if comp['estado']=='NUEVO' and not sin_ficha:
                            c1,c2=buscar_conductor(fila['nombre_uno']),buscar_conductor(fila['nombre_dos'])
                            if c1 and c2:
                                from conductores.models import Salida
                                previa=Salida.objects.filter(fecha=fila['fecha'],origen=fila['origen'],destino=fila['destino'],conductor_uno=c1,conductor_dos=c2,clave_confirmada__isnull=False).exclude(clave=fila['clave']).select_related('importacion').order_by('fecha','hora').first()
                                if previa:
                                    discordancias.append({'titulo':'Posible modificación de un viaje existente','detalle':f"Ya hay un viaje registrado el {previa.fecha} {previa.hora:%H:%M} en bus {previa.bus} ({previa.importacion.nombre}). Revíselo en Programación y embarque para evitar duplicados; si es un cambio, valórelo desde la comparación del reporte original.",'filas':[{'fila':fila['fila'],'fecha':str(fila['fecha']),'hora':str(fila['hora']),'recorrido':f"{fila['origen']} → {fila['destino']} · {fila['bus']}"}]})
                    if discordancias:
                        request.session['discordancias_itinerario']={'archivo':archivo.name,'items':discordancias}
                        request.session.modified=True
                        return redirect('/movil/ventas/')
                    if any(c['estado'] in ('CAMBIO','CONFLICTO','PENDIENTE') for c in comparacion):
                        from .revision_itinerario import preparar
                        preparar(request.session,archivo.name,filas,comparacion,contenido)
                        return redirect('/movil/ventas/')
                    datos={'nombre':archivo.name,'contenido':base64.b64encode(contenido).decode()}
                elif accion=='importar_pasajeros':
                    archivo=request.FILES.get('archivo')
                    if not archivo or archivo.size>1_000_000:raise Problema('Seleccione un CSV de hasta 1 MB.')
                    datos={'viaje':request.POST['viaje'],'csv':archivo.read().decode('utf-8-sig')}
                elif accion=='asignar_embarque':
                    datos['conductores']=request.POST.get('conductores')=='on'
                elif accion=='asignar':
                    datos['embarque_conductor']=request.POST.get('embarque_conductor')=='on'
                    datos['fin_previsto']=request.POST['fin_previsto']+'-05:00'
                elif accion=='resolver_incidencia':
                    pass
                else:raise Problema('Acción no permitida en Ventas.')
                resultado=gestionar(accion,perfil,datos,permitir_correccion=True)
                messages.success(request,resultado['mensaje'])
        except (Problema,ValidationError,ValueError,KeyError,ObjectDoesNotExist) as e:
            if request.POST.get('accion')=='validar_comparacion' and request.session.get('revision_itinerario'):
                revision=request.session['revision_itinerario']
                for cambio in revision['cambios']:
                    for diferencia in cambio['diferencias']:
                        if diferencia.get('codigo'):
                            nombre=f"c_{cambio['fila']}_{diferencia['codigo']}"
                            diferencia['valor']=request.POST.get(nombre,diferencia['valor'])[:180]
                request.session['revision_itinerario']=revision
            messages.error(request,getattr(e,'mensaje',str(e)))
        url='/movil/ventas/'
        if request.POST.get('viaje','').isdigit():url+='?viaje='+request.POST['viaje']
        return redirect(url)
    from .registro_ventas import contexto_registro
    import time
    if request.session.get('revision_itinerario',{}).get('vence',float('inf'))<time.time():
        from .revision_itinerario import descartar
        descartar(request.session)
    context=contexto_registro(request)
    context.update({'revision_itinerario':request.session.get('revision_itinerario'),'discordancias_itinerario':request.session.get('discordancias_itinerario')})
    return render(request,'movil/ventas.html',context)
