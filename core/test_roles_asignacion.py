"""Asignación de roles: solo administradores, con protecciones de bloqueo."""
from django.test import TestCase
from django.urls import reverse

from core.models import Usuario


class RolesAsignacionTests(TestCase):
    def setUp(self):
        self.url = reverse('roles_asignacion')
        self.admin = Usuario.objects.create_user(
            'admin_sistema', email='admin@example.invalid', dni='10000001',
            rol='ADMINISTRADOR')
        self.contadora = Usuario.objects.create_user(
            'contadora_roles', email='contadora@example.invalid', dni='10000002',
            rol='CONTADORA')
        self.boleteria = Usuario.objects.create_user(
            'boleteria_roles', email='boleteria@example.invalid', dni='10000003',
            rol='BOLETERIA')

    def post_rol(self, usuario, rol):
        return self.client.post(self.url, {'usuario': usuario.pk, 'rol': rol})

    def test_administrador_asigna_rol_y_dashboard_lo_enlaza(self):
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse('dashboard')), '/administracion/roles/')
        pagina = self.client.get(self.url)
        self.assertEqual(pagina.status_code, 200)
        self.assertContains(pagina, 'Asignación de roles')
        self.assertContains(pagina, 'Gerente General')
        self.post_rol(self.boleteria, 'CONDUCTOR')
        self.boleteria.refresh_from_db()
        self.assertEqual(self.boleteria.rol, 'CONDUCTOR')

    def test_no_administrador_recibe_403_y_nada_cambia(self):
        self.client.force_login(self.contadora)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.post_rol(self.boleteria, 'CONTADORA').status_code, 403)
        self.boleteria.refresh_from_db()
        self.assertEqual(self.boleteria.rol, 'BOLETERIA')

    def test_anonimo_redirige_a_login(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)

    def test_no_puede_cambiar_su_propio_rol(self):
        self.client.force_login(self.admin)
        self.post_rol(self.admin, 'BOLETERIA')
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.rol, 'ADMINISTRADOR')

    def test_rol_invalido_no_cambia_nada(self):
        self.client.force_login(self.admin)
        self.post_rol(self.boleteria, 'SUPERADMIN')
        self.boleteria.refresh_from_db()
        self.assertEqual(self.boleteria.rol, 'BOLETERIA')

    def test_superusuario_protegido_y_ultimo_administrador(self):
        jefe = Usuario.objects.create_superuser(
            'jefe_total', email='jefe@example.invalid', dni='10000004')
        self.client.force_login(jefe)
        self.post_rol(jefe, 'BOLETERIA')
        jefe.refresh_from_db()
        self.assertTrue(jefe.is_superuser)
        # self.admin es el único ADMINISTRADOR sin superusuario: no se degrada.
        self.client.force_login(jefe)
        self.post_rol(self.admin, 'CONTADORA')
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.rol, 'ADMINISTRADOR')
        # Con otro administrador presente, sí puede cambiarse.
        otro_admin = Usuario.objects.create_user(
            'admin_dos', email='admin2@example.invalid', dni='10000005',
            rol='ADMINISTRADOR')
        self.post_rol(otro_admin, 'CONTADORA')
        otro_admin.refresh_from_db()
        self.assertEqual(otro_admin.rol, 'CONTADORA')
