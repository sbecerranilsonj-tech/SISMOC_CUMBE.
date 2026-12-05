from datetime import date, time
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase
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

    def test_previa_no_escribe_y_compara_viaje(self):
        self.preparar()
        pagina = self.client.get(f'/movil/buses/?desde=2026-08-01&hasta=2026-08-01&salida={self.s.pk}')
        self.assertContains(pagina, 'data-manifiesto-form')
        self.assertContains(pagina, 'data-pasajero-asiento')
        self.assertContains(pagina, 'accept=".xls,.xlsx"')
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
        self.assertEqual(err.status_code, 400)
        self.assertIn('placa', err.json()['error'])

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
