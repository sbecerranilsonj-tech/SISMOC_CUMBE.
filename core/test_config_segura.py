"""Los ajustes de despliegue exigen claves reales y sin comodín."""
import os
import subprocess
import sys

from django.conf import settings
from django.test import SimpleTestCase


class ConfigSeguraTests(SimpleTestCase):
    def test_sin_claves_el_arranque_falla(self):
        entorno = {**os.environ,
                   'SISMOC_LOAD_DOTENV': 'False',
                   'DEBUG': 'False',
                   'DJANGO_SETTINGS_MODULE': 'config.settings'}
        entorno.pop('SECRET_KEY', None)
        entorno.pop('JWT_SIGNING_KEY', None)
        resultado = subprocess.run(
            [sys.executable, '-c', 'import config.settings'],
            cwd=settings.BASE_DIR, env=entorno, capture_output=True, text=True)
        self.assertNotEqual(resultado.returncode, 0)
        self.assertIn('SECRET_KEY', resultado.stderr)

    def test_clave_jwt_independiente(self):
        self.assertTrue(hasattr(settings, 'JWT_SIGNING_KEY'))
        self.assertGreaterEqual(len(settings.JWT_SIGNING_KEY), 32)
        self.assertNotEqual(settings.JWT_SIGNING_KEY, settings.SECRET_KEY)

    def test_cors_cerrado_con_debug_apagado(self):
        # El runner de pruebas fuerza DEBUG=False, así que el comodín CORS se
        # evalúa en un subproceso que reproduce la configuración de despliegue.
        entorno = {**os.environ,
                   'SISMOC_LOAD_DOTENV': 'False',
                   'DEBUG': 'False',
                   'SECRET_KEY': 'clave-de-prueba-' * 5,
                   'JWT_SIGNING_KEY': 'firma-de-prueba-' * 3,
                   'DB_ENGINE': 'django.db.backends.sqlite3',
                   'DB_NAME': ':memory:',
                   'DATABASE_URL': 'postgresql://prueba:prueba@127.0.0.1:5432/prueba',
                   'DJANGO_SETTINGS_MODULE': 'config.settings'}
        codigo = 'import config.settings as s; print(s.CORS_ALLOW_ALL_ORIGINS)'
        resultado = subprocess.run(
            [sys.executable, '-c', codigo],
            cwd=settings.BASE_DIR, env=entorno, capture_output=True, text=True)
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        self.assertEqual(resultado.stdout.strip(), 'False')
