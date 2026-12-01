from django.contrib.auth import get_user_model
from django.test import TestCase


class GuiaRapidaTests(TestCase):
    def test_guia_rapida_aparece_en_el_dashboard(self):
        usuario = get_user_model().objects.create_user(
            'guia_rapida', email='guia@example.invalid',
            dni='31313131', rol='CONTADORA')
        self.client.force_login(usuario)
        respuesta = self.client.get('/', SERVER_NAME='127.0.0.1')
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Guía rápida')
        self.assertContains(respuesta, 'Paso 1 de')
        self.assertContains(respuesta, 'Siguiente')
        self.assertContains(respuesta, 'Omitir')
