"""Ajustes específicos del despliegue en Vercel, comprobados en un proceso aparte."""
import json
import os
import subprocess
import sys
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase


class AjustesVercelTests(SimpleTestCase):
    def ajustes(self, **extra):
        env = {
            clave: valor for clave, valor in os.environ.items()
            if not clave.startswith('RAILWAY_') and clave not in {
                'DATABASE_URL', 'VERCEL', 'VERCEL_URL',
                'VERCEL_PROJECT_PRODUCTION_URL', 'DATA_DIR',
            }
        }
        env.update({
            'SISMOC_LOAD_DOTENV': 'False',
            'SISMOC_EDITION': 'demostracion',
            'DEBUG': 'False',
            'VERCEL': '1',
            'VERCEL_URL': 'sismoc-prueba.vercel.app',
            'VERCEL_PROJECT_PRODUCTION_URL': 'sismoc.vercel.app',
            'SECRET_KEY': 'clave-de-prueba-' * 4,
            'JWT_SIGNING_KEY': 'firma-de-prueba-' * 3,
            'DATABASE_URL': 'postgresql://usuario:clave@localhost:5432/prueba',
            'ALLOWED_HOSTS': 'localhost',
            **extra,
        })
        codigo = (
            'import json\n'
            'from config import settings as s\n'
            'print(json.dumps({\n'
            '  "hosts": s.ALLOWED_HOSTS,\n'
            '  "csrf": s.CSRF_TRUSTED_ORIGINS,\n'
            '  "data_dir": str(s.DATA_DIR),\n'
            '  "https": s.SECURE_SSL_REDIRECT,\n'
            '  "engine": s.DATABASES["default"]["ENGINE"],\n'
            '  "debug": s.DEBUG,\n'
            '}))\n'
        )
        salida = subprocess.run(
            [sys.executable, '-c', codigo],
            cwd=settings.BASE_DIR, env=env,
            capture_output=True, text=True, check=True,
        )
        return json.loads(salida.stdout)

    def test_dominios_de_vercel_y_directorio_escribible(self):
        ajustes = self.ajustes()
        self.assertIn('sismoc-prueba.vercel.app', ajustes['hosts'])
        self.assertIn('sismoc.vercel.app', ajustes['hosts'])
        self.assertIn('https://sismoc-prueba.vercel.app', ajustes['csrf'])
        self.assertIn('https://sismoc.vercel.app', ajustes['csrf'])
        self.assertEqual(ajustes['data_dir'], str(Path('/tmp')))
        self.assertTrue(ajustes['https'])
        self.assertFalse(ajustes['debug'])
        self.assertEqual(ajustes['engine'], 'django.db.backends.postgresql')

    def test_data_dir_configurado_reemplaza_el_temporal(self):
        ajustes = self.ajustes(DATA_DIR=str(Path(settings.BASE_DIR) / 'datos_prueba'))
        self.assertEqual(
            ajustes['data_dir'],
            str(Path(settings.BASE_DIR) / 'datos_prueba'),
        )
