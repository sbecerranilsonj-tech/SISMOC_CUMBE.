from datetime import date, time
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from conductores.models import Salida
from reportlab.pdfgen import canvas

from .manifiesto_pdf import comparar_manifiesto, leer_manifiesto_pdf
from . import test_itinerarios_compartidos as base
from .models import Operacion, Pasajero


class ManifiestoPDFTests(SimpleTestCase):
    def archivo(self, cabecera='CDD-197 SCANIA 2026-12-03 07:00:00', asiento=1, duplicado=False):
        output = BytesIO()
        pdf = canvas.Canvas(output)
        lineas = (
            cabecera, 'Chiclayo Cajamarca', 'SALDANA SANGAY ANSELMO D42122835',
            'EDILBERTO IRIGOIN TORRES W27428118', 'RESPONSABLE 60', '1 1',
            f'{asiento} PASAJERO DE PRUEBA 01234567 PERU 34 BP98-11049 S/ 50',
        )
        if duplicado:
            lineas += ('1 SEGUNDA PERSONA 87654321 PERU 32 BP98-11050 S/ 40',)
        for i, linea in enumerate(lineas):
            pdf.drawString(40, 800 - 25 * i, linea)
        pdf.save()
        return SimpleUploadedFile('manifiesto.pdf', output.getvalue(), content_type='application/pdf')

    def test_extrae_cabecera_pasajeros_y_huecos_sin_crear_ficticios(self):
        m = leer_manifiesto_pdf(self.archivo())
        self.assertEqual((m['fecha'], m['hora'], m['bus']), (date(2026, 12, 3), time(7), 'CDD-197'))
        self.assertEqual((m['capacidad'], m['ocupados']), (60, 1))
        self.assertEqual(m['vacios'][:3], [2, 3, 4])
        self.assertEqual(m['pasajeros'][0]['documento'], '01234567')

    def test_rechaza_pdf_con_cabecera_de_otro_viaje(self):
        m = leer_manifiesto_pdf(self.archivo())
        viaje = SimpleNamespace(fecha=m['fecha'], hora=m['hora'], bus='OTRO',
            origen='CHICLAYO', destino='CAJAMARCA', nombre_uno='SALDAÑA SANGAY ANSELMO',
            nombre_dos='EDILBERTO IRIGOIN TORRES', conductor_uno_id=None, conductor_dos_id=None)
        with self.assertRaisesMessage(ValueError, 'placa'):
            comparar_manifiesto(m, viaje)
        viaje.bus = 'CDD-197'
        viaje.nombre_dos = 'OTRO CONDUCTOR'
        with self.assertRaisesMessage(ValueError, 'conductores'):
            comparar_manifiesto(m, viaje)
        viaje.nombre_dos = 'EDILBERTO IRIGOIN TORRES'
        viaje.fecha = date(2026, 12, 4)
        with self.assertRaisesMessage(ValueError, 'fecha'):
            comparar_manifiesto(m, viaje)

    def test_rechaza_asiento_fuera_de_capacidad(self):
        with self.assertRaisesMessage(ValueError, 'asiento'):
            leer_manifiesto_pdf(self.archivo(asiento=61))
        with self.assertRaisesMessage(ValueError, 'asiento'):
            leer_manifiesto_pdf(self.archivo(duplicado=True))

    def test_rechaza_archivo_no_pdf(self):
        with self.assertRaises(ValueError):
            leer_manifiesto_pdf(SimpleUploadedFile('x.pdf', b'no es un PDF'))

    def test_detecta_asientos_duplicados_y_no_asume_piso(self):
        from .manifiesto_pdf import filas_para_importar
        m = leer_manifiesto_pdf(self.archivo())
        m['pasajeros'].append(dict(m['pasajeros'][0]))
        with self.assertRaisesMessage(ValueError, 'ubicar'):
            filas_para_importar(m, {'piso1': 12, 'piso2': 48, 'numeracion': 'por_piso'}, {})


class CargaManifiestoTests(TestCase):
    setUp = base.ItinerariosCompartidosTests.setUp

    def archivo(self, bus='BUS-1', nota=''):
        output = BytesIO()
        pdf = canvas.Canvas(output)
        lineas = [f'{bus} SCANIA 2026-08-01 07:00:00', 'Chiclayo Cajamarca',
            'UNO PRUEBA D42122835', 'DOS PRUEBA W27428118', 'RESPONSABLE 60', '1 1',
            '1 ANA PRUEBA 00123456 PERU 34 BP98-11049 S/ 50' + (' ' + nota if nota else '')]
        for i, linea in enumerate(lineas):
            pdf.drawString(40, 800 - i * 25, linea)
        pdf.save()
        return SimpleUploadedFile('manifiesto.pdf', output.getvalue(), content_type='application/pdf')

    def preparar(self):
        self.s.bus = 'BUS-1'
        self.s.origen = 'CHICLAYO'
        self.s.destino = 'CAJAMARCA'
        self.s.save(update_fields=['bus', 'origen', 'destino'])
        self.client.post('/movil/buses/', {'accion': 'abrir', 'salida': self.s.pk})

    def test_revisa_cabecera_manual_sin_sobrescribir_datos_conservados(self):
        self.preparar()
        self.s.fecha = timezone.localdate()
        self.s.estado_operativo = 'PROGRAMADO'
        self.s.original['origen_programacion'] = 'MANUAL'
        self.s.save(update_fields=['fecha', 'estado_operativo', 'original'])
        otro = Salida.objects.create(importacion=self.lote, fila=99,
            fecha=self.s.fecha.replace(year=self.s.fecha.year - 1),
            hora=self.s.hora, bus='BUS-2', origen='CHICLAYO', destino='CAJAMARCA',
            conductor_uno=self.c1, conductor_dos=self.c2, clave='f'*64)
        op = Operacion.objects.get(salida=self.s)
        op.distribucion_asientos = {'piso1': 12, 'piso2': 48,
            'numeracion': 'continua', 'confirmada': True}
        op.save(update_fields=['distribucion_asientos'])
        def archivo():
            return self.archivo(bus='BUS-2')
        with patch('movil.manifiesto_pdf.leer_manifiesto_pdf') as lector:
            base = leer_manifiesto_pdf(archivo())
            base['fecha'] = self.s.fecha
            lector.return_value = base
            previa = self.client.post('/movil/buses/', {
                'accion': 'pasajeros_pdf_previa', 'salida': self.s.pk,
                'archivo': archivo()}).json()
            self.assertTrue(previa['cabecera_editable'])
            self.assertEqual([d['campo'] for d in previa['diferencias_viaje']], ['placa'])
            datos = {'accion': 'pasajeros_pdf_revision', 'salida': self.s.pk,
                'archivo': archivo(), 'huella_cabecera': previa['huella_cabecera'],
                'huella_anteriores': previa['huella_anteriores'], 'viaje_placa': 'pdf'}
            respuesta = self.client.post('/movil/buses/', datos, follow=True)
            self.assertNotIn('error', [m.level_tag for m in respuesta.context['messages']],
                [str(m) for m in respuesta.context['messages']])
        self.s.refresh_from_db()
        self.assertEqual(self.s.bus, 'BUS-2')
        self.assertEqual(Pasajero.objects.count(), 1)
        self.assertEqual(otro.bus, 'BUS-2')

    def test_cabecera_conservada_importa_pasajeros_sin_modificar_la_salida(self):
        self.preparar()
        self.s.fecha = timezone.localdate()
        self.s.estado_operativo = 'PROGRAMADO'
        self.s.original['origen_programacion'] = 'MANUAL'
        self.s.save(update_fields=['fecha', 'estado_operativo', 'original'])
        op = Operacion.objects.get(salida=self.s)
        op.distribucion_asientos = {'piso1': 12, 'piso2': 48,
            'numeracion': 'continua', 'confirmada': True}
        op.save(update_fields=['distribucion_asientos'])
        with patch('movil.manifiesto_pdf.leer_manifiesto_pdf') as lector:
            m = leer_manifiesto_pdf(self.archivo(bus='BUS-2'))
            m['fecha'] = self.s.fecha
            lector.return_value = m
            previa = self.client.post('/movil/buses/', {
                'accion': 'pasajeros_pdf_previa', 'salida': self.s.pk,
                'archivo': self.archivo()}).json()
            respuesta = self.client.post('/movil/buses/', {
                'accion': 'pasajeros_pdf_revision', 'salida': self.s.pk,
                'archivo': self.archivo(), 'viaje_placa': 'anterior',
                'huella_cabecera': previa['huella_cabecera'],
                'huella_anteriores': previa['huella_anteriores']}, follow=True)
        self.assertNotIn('error', [m.level_tag for m in respuesta.context['messages']],
            [str(m) for m in respuesta.context['messages']])
        self.s.refresh_from_db()
        self.assertEqual(self.s.bus, 'BUS-1')
        self.assertEqual(Pasajero.objects.count(), 1)

    def test_rechaza_cabecera_importada_y_firma_vieja(self):
        self.preparar()
        from .revision_manifiesto import resolver_cabecera, huella_cabecera
        m = leer_manifiesto_pdf(self.archivo(bus='BUS-2'))
        op = Operacion.objects.get(salida=self.s)
        with self.assertRaisesMessage(ValueError, 'manuales'):
            resolver_cabecera(op, m, {'viaje_placa': 'pdf'}, 'firma', self.u)
        self.s.original['origen_programacion'] = 'MANUAL'
        self.s.fecha = timezone.localdate()
        self.s.estado_operativo = 'PROGRAMADO'
        self.s.save(update_fields=['original', 'fecha', 'estado_operativo'])
        op = Operacion.objects.get(pk=op.pk)
        firma = huella_cabecera(self.s, m)
        m['pasajeros'][0]['nombre'] = 'OTRO'
        with self.assertRaisesMessage(ValueError, 'cambió'):
            resolver_cabecera(op, m, {'viaje_placa': 'pdf'}, firma, self.u)

    def test_no_reemplaza_conductor_pdf_sin_ficha(self):
        self.preparar()
        from .revision_manifiesto import resolver_cabecera, huella_cabecera
        self.s.fecha = timezone.localdate()
        self.s.estado_operativo = 'PROGRAMADO'
        self.s.original['origen_programacion'] = 'MANUAL'
        self.s.save(update_fields=['fecha', 'estado_operativo', 'original'])
        op = Operacion.objects.get(salida=self.s)
        manifiesto = leer_manifiesto_pdf(self.archivo())
        manifiesto['fecha'] = self.s.fecha
        manifiesto['conductores'][1] = 'CONDUCTOR NO REGISTRADO'
        with self.assertRaisesMessage(ValueError, 'única ficha'):
            resolver_cabecera(op, manifiesto, {'viaje_conductores': 'pdf'},
                              huella_cabecera(self.s, manifiesto), self.u)
        self.s.refresh_from_db()
        self.assertEqual(self.s.conductor_dos_id, self.c2.pk)

    def test_distribucion_confirmada_con_otra_capacidad_no_pide_reconfirmar(self):
        self.preparar()
        from .revision_manifiesto import aplicar, huella
        op = Operacion.objects.get(salida=self.s)
        op.distribucion_asientos = {'piso1': 12, 'piso2': 48,
            'numeracion': 'continua', 'confirmada': True}
        op.save(update_fields=['distribucion_asientos'])
        manifiesto = leer_manifiesto_pdf(self.archivo())
        manifiesto['capacidad'] = 56
        with self.assertRaisesMessage(ValueError, '60 asientos'):
            aplicar(op, manifiesto, {}, huella([]), {}, self.u, 'prueba.pdf')
        self.assertFalse(Pasajero.objects.exists())

    def test_llena_solo_asientos_numerados_en_pdf_y_deja_huecos_libres(self):
        self.preparar()
        from .revision_manifiesto import aplicar, huella
        op = Operacion.objects.get(salida=self.s)
        op.distribucion_asientos = {'piso1': 12, 'piso2': 48,
            'numeracion': 'continua', 'confirmada': True}
        op.save(update_fields=['distribucion_asientos'])
        manifiesto = leer_manifiesto_pdf(self.archivo())
        asientos = set(range(1, 61)) - {34, 38, 58, 59}
        manifiesto['pasajeros'] = [
            {'asiento': n, 'nombre': f'PASAJERO {n}', 'documento': f'{n:08d}',
             'edad': 30, 'referencia': f'BP-{n}', 'nota': ''}
            for n in sorted(asientos)]
        nuevos, _ = aplicar(op, manifiesto, {}, huella([]), {}, self.u, 'prueba.pdf')
        self.assertEqual(nuevos, 56)
        self.assertEqual(set(Pasajero.objects.values_list('asiento', flat=True)), asientos)
        self.assertEqual(Pasajero.objects.filter(piso=1).count(), 12)
        self.assertEqual(Pasajero.objects.filter(piso=2).count(), 44)

    def test_previa_no_escribe_y_compara_viaje(self):
        self.preparar()
        pagina = self.client.get(f'/movil/buses/?desde=2026-08-01&hasta=2026-08-01&salida={self.s.pk}')
        self.assertContains(pagina, 'data-manifiesto-form')
        self.assertContains(pagina, 'data-manifiesto-select')
        self.assertContains(pagina, 'data-manifiesto-dialog')
        self.assertContains(pagina, 'Subir pasajeros')
        self.assertNotContains(pagina, 'Subir Excel')
        self.assertNotContains(pagina, 'Plantilla Excel')
        self.assertContains(pagina, 'Ver pasajeros del PDF')
        self.assertContains(pagina, 'data-manifiesto-lista')
        self.assertContains(pagina, 'data-manifiesto-filas')
        self.assertContains(pagina, 'Analizando el manifiesto')
        self.assertContains(pagina, 'manifiesto_pdf.js?v=20261216-cabecera3')
        self.assertContains(pagina, 'data-manifiesto-revision-lista')
        self.assertNotContains(pagina, 'Revisar manifiesto</button>')
        self.assertContains(pagina, 'data-pasajero-asiento')
        self.assertContains(pagina, 'accept=".pdf,application/pdf"')
        respuesta = self.client.post('/movil/buses/', {
            'accion': 'pasajeros_pdf_previa', 'salida': self.s.pk, 'archivo': self.archivo()})
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        self.assertEqual(respuesta['Cache-Control'], 'no-store')
        self.assertEqual(respuesta.json()['vacios'][:2], [2, 3])
        self.assertFalse(Pasajero.objects.exists())
        self.assertFalse(Operacion.objects.get(salida=self.s).distribucion_asientos)
        err = self.client.post('/movil/buses/', {
            'accion': 'pasajeros_pdf_previa', 'salida': self.s.pk,
            'archivo': self.archivo(bus='OTRO-1')})
        self.assertEqual(err.status_code, 200)
        self.assertEqual(err.json()['diferencias_viaje'][0]['campo'], 'placa')
        self.assertFalse(Pasajero.objects.exists())

    def test_previa_distingue_pasajero_reemplazado_y_ausente(self):
        self.preparar()
        op = Operacion.objects.get(salida=self.s)
        Pasajero.objects.create(operacion=op, referencia='ANT-1', nombre='ANTES UNO',
            documento='12345678', piso=1, asiento=1, origen='CHICLAYO',
            destino='CAJAMARCA', punto='CHICLAYO')
        Pasajero.objects.create(operacion=op, referencia='ANT-2', nombre='ANTES DOS',
            documento='87654321', piso=1, asiento=2, origen='CHICLAYO',
            destino='CAJAMARCA', punto='CHICLAYO')
        respuesta = self.client.post('/movil/buses/', {
            'accion': 'pasajeros_pdf_previa', 'salida': self.s.pk, 'archivo': self.archivo()})
        self.assertEqual(respuesta.status_code, 200)
        filas = {fila['asiento']: fila for fila in respuesta.json()['comparacion']}
        self.assertEqual(filas[1]['anterior']['referencia'], 'ANT-1')
        self.assertEqual(filas[1]['nuevo']['referencia'], 'BP98-11049')
        self.assertIsNone(filas[2]['nuevo'])
        self.assertEqual(Pasajero.objects.count(), 2)

    def test_revision_elije_pasajero_nuevo_y_descarta_ausente_solo_al_confirmar(self):
        self.preparar()
        op = Operacion.objects.get(salida=self.s)
        op.distribucion_asientos = {'piso1': 12, 'piso2': 48, 'numeracion': 'continua', 'confirmada': True}
        op.save(update_fields=['distribucion_asientos'])
        for asiento in (1, 2):
            Pasajero.objects.create(operacion=op, referencia=f'ANT-{asiento}',
                nombre=f'ANTERIOR {asiento}', documento=f'0000000{asiento}',
                piso=1, asiento=asiento, origen='CHICLAYO',
                destino='CAJAMARCA', punto='CHICLAYO')
        previa = self.client.post('/movil/buses/', {
            'accion': 'pasajeros_pdf_previa', 'salida': self.s.pk, 'archivo': self.archivo()})
        from .revision_manifiesto import huella, pasajeros_actuales
        self.assertEqual(previa.json()['huella_anteriores'], huella(pasajeros_actuales(op)))
        datos = {'accion': 'pasajeros_pdf_revision', 'salida': self.s.pk,
            'archivo': self.archivo(), 'huella_anteriores': previa.json()['huella_anteriores'],
            'decision_1': 'pdf', 'decision_2': 'descartar'}
        respuesta = self.client.post('/movil/buses/', datos, follow=True)
        self.assertEqual(respuesta.status_code, 200)
        self.assertNotIn('error', [m.level_tag for m in respuesta.context['messages']],
            [str(m) for m in respuesta.context['messages']])
        self.assertEqual(list(Pasajero.objects.values_list('referencia', flat=True)), ['BP98-11049'])

    def test_revision_exige_decisiones_y_no_toca_embarcados(self):
        self.preparar()
        op = Operacion.objects.get(salida=self.s)
        op.distribucion_asientos = {'piso1': 12, 'piso2': 48, 'numeracion': 'continua', 'confirmada': True}
        op.save(update_fields=['distribucion_asientos'])
        p = Pasajero.objects.create(operacion=op, referencia='ANT-1',
            nombre='ANTERIOR', documento='12345678', piso=1, asiento=1,
            origen='CHICLAYO', destino='CAJAMARCA', punto='CHICLAYO', estado='EMBARCADO')
        previa = self.client.post('/movil/buses/', {
            'accion': 'pasajeros_pdf_previa', 'salida': self.s.pk, 'archivo': self.archivo()}).json()
        base = {'accion': 'pasajeros_pdf_revision', 'salida': self.s.pk,
            'huella_anteriores': previa['huella_anteriores']}
        self.client.post('/movil/buses/', {**base, 'archivo': self.archivo()})
        self.assertEqual(Pasajero.objects.get(pk=p.pk).referencia, 'ANT-1')
        self.client.post('/movil/buses/', {**base, 'archivo': self.archivo(), 'decision_1': 'pdf'})
        self.assertEqual(Pasajero.objects.get(pk=p.pk).referencia, 'ANT-1')

    def test_revision_manual_y_firma_antigua_no_pierden_datos(self):
        self.preparar()
        op = Operacion.objects.get(salida=self.s)
        op.distribucion_asientos = {'piso1': 12, 'piso2': 48, 'numeracion': 'continua', 'confirmada': True}
        op.save(update_fields=['distribucion_asientos'])
        p = Pasajero.objects.create(operacion=op, referencia='ANT-1',
            nombre='ANTERIOR', documento='12345678', piso=1, asiento=1,
            origen='CHICLAYO', destino='CAJAMARCA', punto='CHICLAYO')
        previa = self.client.post('/movil/buses/', {
            'accion': 'pasajeros_pdf_previa', 'salida': self.s.pk, 'archivo': self.archivo()}).json()
        p.nombre = 'MODIFICADO DESPUES'
        p.save(update_fields=['nombre'])
        datos = {'accion': 'pasajeros_pdf_revision', 'salida': self.s.pk,
            'huella_anteriores': previa['huella_anteriores'], 'decision_1': 'manual',
            'manual_nombre_1': 'CORREGIDO', 'manual_documento_1': '87654321',
            'manual_referencia_1': 'COR-1'}
        self.client.post('/movil/buses/', {**datos, 'archivo': self.archivo()})
        p.refresh_from_db()
        self.assertEqual(p.nombre, 'MODIFICADO DESPUES')
        otra = self.client.post('/movil/buses/', {
            'accion': 'pasajeros_pdf_previa', 'salida': self.s.pk, 'archivo': self.archivo()}).json()
        self.client.post('/movil/buses/', {
            **datos, 'huella_anteriores': otra['huella_anteriores'], 'archivo': self.archivo()})
        self.assertEqual(list(Pasajero.objects.values_list('referencia', 'nombre')),
            [('COR-1', 'CORREGIDO')])

    def test_revision_conserva_anterior_y_rechaza_boletos_duplicados(self):
        self.preparar()
        op = Operacion.objects.get(salida=self.s)
        op.distribucion_asientos = {'piso1': 12, 'piso2': 48, 'numeracion': 'continua', 'confirmada': True}
        op.save(update_fields=['distribucion_asientos'])
        p = Pasajero.objects.create(operacion=op, referencia='ANT-1',
            nombre='ANTERIOR', documento='12345678', piso=1, asiento=1,
            origen='CHICLAYO', destino='CAJAMARCA', punto='CHICLAYO')
        previa = self.client.post('/movil/buses/', {
            'accion': 'pasajeros_pdf_previa', 'salida': self.s.pk, 'archivo': self.archivo()}).json()
        datos = {'accion': 'pasajeros_pdf_revision', 'salida': self.s.pk,
            'huella_anteriores': previa['huella_anteriores'], 'decision_1': 'anterior'}
        self.client.post('/movil/buses/', {**datos, 'archivo': self.archivo()})
        self.assertEqual(Pasajero.objects.get().pk, p.pk)
        self.assertEqual(Pasajero.objects.get().nombre, 'ANTERIOR')
        previa = self.client.post('/movil/buses/', {
            'accion': 'pasajeros_pdf_previa', 'salida': self.s.pk, 'archivo': self.archivo()}).json()
        self.client.post('/movil/buses/', {**datos,
            'huella_anteriores': previa['huella_anteriores'], 'archivo': self.archivo(),
            'decision_1': 'manual', 'manual_referencia_1': '', 'manual_nombre_1': 'X',
            'manual_documento_1': '12345678'})
        self.assertEqual(Pasajero.objects.get().referencia, 'ANT-1')

    def test_revision_conserva_anterior_sin_exigir_correccion_de_observacion(self):
        self.preparar()
        op = Operacion.objects.get(salida=self.s)
        op.distribucion_asientos = {'piso1': 12, 'piso2': 48, 'numeracion': 'continua', 'confirmada': True}
        op.save(update_fields=['distribucion_asientos'])
        p = Pasajero.objects.create(operacion=op, referencia='ANT-1',
            nombre='ANTERIOR', documento='12345678', piso=1, asiento=1,
            origen='CHICLAYO', destino='CAJAMARCA', punto='cruce de Zaña')
        from .revision_manifiesto import aplicar, huella, pasajeros_actuales
        manifiesto = {
            'bus': 'BUS-1', 'fecha': self.s.fecha, 'hora': self.s.hora,
            'origen': 'CHICLAYO', 'destino': 'CAJAMARCA',
            'conductores': ['UNO PRUEBA', 'DOS PRUEBA'], 'capacidad': 60,
            'pasajeros': [{
                'asiento': 1, 'referencia': 'BP98-11049', 'nombre': 'ANA PRUEBA',
                'documento': '00123456', 'edad': 34, 'nota': 'sube en za\ufffda',
            }],
        }
        aplicar(op, manifiesto, {'decision_1': 'anterior'}, huella(pasajeros_actuales(op)), {}, self.u, 'manifiesto.pdf')
        p.refresh_from_db()
        self.assertEqual(p.referencia, 'ANT-1')
        self.assertEqual(p.punto, 'cruce de Zaña')

    def test_confirmar_pisos_importa_reimporta_y_no_reescribe_verificado(self):
        self.preparar()
        datos = {'accion': 'pasajeros_pdf', 'salida': self.s.pk, 'piso1': 12, 'piso2': 48}
        self.client.post('/movil/buses/', {**datos, 'archivo': self.archivo()})
        p = Pasajero.objects.get()
        self.assertEqual((p.piso, p.asiento, p.documento), (1, 1, '00123456'))
        self.assertEqual(Operacion.objects.get(salida=self.s).distribucion_asientos['piso2'], 48)
        p.estado = 'EMBARCADO'
        p.save(update_fields=['estado'])
        self.client.post('/movil/buses/', {**datos, 'archivo': self.archivo()})
        self.assertEqual(Pasajero.objects.count(), 1)
        p.refresh_from_db()
        self.assertEqual(p.estado, 'EMBARCADO')

    def test_nota_danada_requiere_correccion_antes_de_guardar(self):
        self.preparar()
        datos = {'accion': 'pasajeros_pdf', 'salida': self.s.pk, 'piso1': 12, 'piso2': 48}
        manifiesto = leer_manifiesto_pdf(self.archivo())
        manifiesto['pasajeros'][0]['nota'] = 'sube Za\uFFFDna'
        with patch('movil.manifiesto_pdf.leer_manifiesto_pdf', return_value=manifiesto):
            self.client.post('/movil/buses/', {**datos, 'archivo': self.archivo()})
            self.assertFalse(Pasajero.objects.exists())
            self.client.post('/movil/buses/', {**datos, 'archivo': self.archivo(),
                                              'correccion_1': 'sube en cruce de Zaña'})
        self.assertEqual(Pasajero.objects.get().punto, 'cruce de Zaña')

    def test_alta_manual_solo_en_asiento_libre(self):
        self.preparar()
        self.client.post('/movil/buses/', {'accion': 'pasajeros_pdf', 'salida': self.s.pk,
            'archivo': self.archivo(), 'piso1': 12, 'piso2': 48})
        datos = {'accion': 'pasajero_manual', 'salida': self.s.pk, 'piso': 1,
            'asiento': 2, 'referencia': 'MAN-2', 'nombre': 'OTRO PASAJERO',
            'documento': '87654321', 'origen': 'CHICLAYO', 'destino': 'CAJAMARCA',
            'punto': 'CRUCE', 'punto_desembarque': 'CHILETE'}
        self.client.post('/movil/buses/', datos)
        self.assertEqual(Pasajero.objects.get(referencia='MAN-2').punto_desembarque, 'CHILETE')
        self.client.post('/movil/buses/', {**datos, 'referencia': 'OTRA'})
        self.assertEqual(Pasajero.objects.count(), 2)

    def test_pdf_de_otro_viaje_no_guarda_distribucion_ni_pasajeros(self):
        self.preparar()
        self.client.post('/movil/buses/', {'accion': 'pasajeros_pdf',
            'salida': self.s.pk, 'archivo': self.archivo(bus='OTRO-1'),
            'piso1': 12, 'piso2': 48})
        self.assertFalse(Pasajero.objects.exists())
        self.assertFalse(Operacion.objects.get(salida=self.s).distribucion_asientos)
        self.client.post('/movil/buses/', {'accion': 'pasajeros_pdf',
            'salida': self.s.pk, 'archivo': self.archivo(),
            'piso1': 10, 'piso2': 49})
        self.assertFalse(Pasajero.objects.exists())
        self.assertFalse(Operacion.objects.get(salida=self.s).distribucion_asientos)

    def test_gerente_solo_consulta_no_puede_previsualizar_ni_importar(self):
        self.preparar()
        self.u.rol = 'GERENTE_GENERAL'
        self.u.save(update_fields=['rol'])
        for accion in ('pasajeros_pdf_previa', 'pasajeros_pdf', 'pasajero_manual'):
            respuesta = self.client.post('/movil/buses/', {
                'accion': accion, 'salida': self.s.pk, 'archivo': self.archivo()})
            self.assertEqual(respuesta.status_code, 403)
        self.assertFalse(Pasajero.objects.exists())
