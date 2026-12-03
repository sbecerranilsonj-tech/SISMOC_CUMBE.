from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class TourGuiadoTests(TestCase):
    """El onboarding interactivo debe estar disponible en las pantallas principales."""

    def setUp(self):
        self.usuario = get_user_model().objects.create_user(
            'tour_guiado', email='tour@example.invalid',
            dni='32323232', rol='CONTADORA')
        self.client.force_login(self.usuario)

    def test_dashboard_incluye_motor_del_tour(self):
        respuesta = self.client.get('/', SERVER_NAME='127.0.0.1')
        self.assertEqual(respuesta.status_code, 200)
        for texto in (
            'Guía del sistema', 'Recorrido general', 'tourCapa', 'tourAyudaFlotante',
            'Paso 1 de', 'Anterior', 'Siguiente', 'Omitir',
        ):
            self.assertContains(respuesta, texto)

    def test_tour_por_modulo_se_declara_en_el_dashboard(self):
        respuesta = self.client.get('/?tour=dashboard', SERVER_NAME='127.0.0.1')
        self.assertEqual(respuesta.status_code, 200)
        for modulo in (
            'Huellero en tiempo real', 'Asistencia y horas extras',
            'Personal y jornadas', 'Control bancario', 'Mis credenciales',
        ):
            self.assertContains(respuesta, modulo)

    def test_pagina_de_credenciales_incluye_su_recorrido(self):
        respuesta = self.client.get(
            reverse('cambiar_credenciales'), SERVER_NAME='127.0.0.1')
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'tourCapa')
        self.assertContains(respuesta, 'tourAyudaFlotante')
        self.assertContains(respuesta, 'Mis credenciales')
