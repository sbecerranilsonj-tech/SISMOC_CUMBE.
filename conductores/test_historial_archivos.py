from datetime import date, time
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from core.models import Usuario
from .models import Importacion, Salida


class HistorialArchivosTests(TestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create_user(
            'historial-excel', email='historial@example.invalid',
            dni='66778899', rol='CONTADORA')
        self.client.force_login(self.usuario)
        self.lotes = []
        for indice, archivo in enumerate(('', 'itinerarios/reporte.xlsx')):
            lote = Importacion.objects.create(
                nombre='Programación manual · sin Excel' if not archivo else 'reporte.xlsx',
                huella=str(indice) * 64, archivo=archivo, estado='VALIDADO',
                inicio=date(2026, 11, 27), fin=date(2026, 11, 27),
                creado_por=self.usuario)
            Salida.objects.create(
                importacion=lote, fila=1, fecha=lote.inicio, hora=time(10),
                bus='BUS', origen='CHICLAYO', destino='JAEN')
            self.lotes.append(lote)

    def test_historial_solo_muestra_excel_sin_eliminar_programaciones(self):
        respuesta = self.client.get(reverse('conductores_importar'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertNotContains(respuesta, 'Programación manual · sin Excel')
        self.assertContains(respuesta, 'reporte.xlsx')
        self.assertContains(respuesta, 'data-abrir-reportes')
        self.assertContains(respuesta, '<dialog id="reportes-itinerarios-dialog"')
        self.assertContains(respuesta, 'data-cerrar-reportes')
        self.assertContains(respuesta, 'Descargar original')
        self.assertEqual([l.pk for l in respuesta.context['lotes']], [self.lotes[1].pk])
        self.assertEqual(respuesta.context['total_registros'], 1)
        self.assertEqual(Salida.objects.count(), 2)
        self.assertEqual(Importacion.objects.count(), 2)

    def test_filtro_manual_no_lo_reintroduce_en_el_historial(self):
        respuesta = self.client.get(
            reverse('conductores_importar'), {'archivo': self.lotes[0].pk})
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.context['lotes'], [])
        self.assertEqual(respuesta.context['total_salidas'], 0)

    def test_importacion_sin_original_esta_en_historial_y_no_descarga(self):
        lote = self.lotes[1]
        lote.archivo = ''
        lote.save(update_fields=['archivo'])
        respuesta = self.client.get(reverse('conductores_importar'))
        self.assertEqual(respuesta.context['total_registros'], 1)
        self.assertContains(respuesta, 'reporte.xlsx')
        self.assertNotContains(respuesta, 'Descargar original')
        self.assertEqual(self.client.get(reverse('conductores_documento', args=[lote.pk])).status_code, 404)

    def test_boton_reportes_parpadea_solo_con_pendientes_de_confirmacion(self):
        respuesta = self.client.get(reverse('conductores_importar'))
        self.assertEqual(respuesta.context['pendientes_confirmacion'], 0)
        self.assertNotContains(respuesta, 'cd-secondary reportes-pendientes')
        lote = Importacion.objects.create(
            nombre='pendiente.xlsx', huella='9' * 64, estado='PENDIENTE',
            inicio=date(2026, 12, 1), fin=date(2026, 12, 1),
            creado_por=self.usuario)
        Salida.objects.create(
            importacion=lote, fila=1, fecha=lote.inicio, hora=time(10),
            bus='BUS', origen='CHICLAYO', destino='JAEN')
        respuesta = self.client.get(reverse('conductores_importar'))
        self.assertEqual(respuesta.context['pendientes_confirmacion'], 1)
        self.assertContains(respuesta, 'cd-secondary reportes-pendientes')
        self.assertContains(respuesta, '1 por validar')

    def test_carga_excel_persiste_salidas_pero_no_archivo(self):
        fila = dict(fila=2, fecha=date(2026, 12, 1), hora=time(10),
                    bus='BUS', origen='CHICLAYO', destino='JAEN',
                    nombre_uno='', nombre_dos='', clave='f' * 64)
        with patch('conductores.views.extraer', return_value=([fila], [])), \
             patch('django.db.models.fields.files.FieldFile.save') as guardar:
            respuesta = self.client.post(reverse('conductores_importar'), {
                'archivo': SimpleUploadedFile('nuevo.xlsx', b'PK\x03\x04datos')})
        self.assertEqual(respuesta.status_code, 302)
        guardar.assert_not_called()
        lote = Importacion.objects.get(nombre='nuevo.xlsx')
        self.assertFalse(lote.archivo)
        self.assertEqual(lote.salidas.get().bus, 'BUS')
        self.assertContains(self.client.get(reverse('conductores_importar')), 'nuevo.xlsx')
