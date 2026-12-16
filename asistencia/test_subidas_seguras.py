"""Las subidas se validan antes de parsearlas."""
from django.core.exceptions import ValidationError
from django.test import TestCase

from core.archivos import validar_archivo_subido


class ArchivoFalso:
    def __init__(self, nombre, tamano, inicio=b'PK\x03\x04'):
        self.name = nombre
        self.size = tamano
        self.inicio = inicio

    def read(self, cantidad=-1):
        return self.inicio

    def seek(self, posicion):
        return posicion


class SubidasSegurasTests(TestCase):
    def test_rechaza_tamano_excesivo(self):
        with self.assertRaises(ValidationError):
            validar_archivo_subido(
                ArchivoFalso('grande.xlsx', 10 * 1024 * 1024 + 1), ('.xlsx',))

    def test_rechaza_extension_no_permitida(self):
        with self.assertRaises(ValidationError):
            validar_archivo_subido(ArchivoFalso('archivo.exe', 10), ('.xlsx',))

    def test_rechaza_xlsx_que_no_es_zip(self):
        with self.assertRaises(ValidationError):
            validar_archivo_subido(
                ArchivoFalso('falso.xlsx', 10, b'NOZIP'), ('.xlsx',), verificar_zip=True)

    def test_rechaza_xls_y_xlsm_con_extension_falsa(self):
        for nombre in ('falso.xls', 'falso.xlsm'):
            with self.subTest(nombre=nombre), self.assertRaises(ValidationError):
                validar_archivo_subido(ArchivoFalso(nombre, 10, b'NOZIP'),
                                       ('.xls', '.xlsm'))

    def test_acepta_xls_clasico_biff_y_xls_renombrado_zip(self):
        # Las exportaciones reales del ZKTeco llegan como .xls BIFF (OLE2),
        # y algunos exportadores guardan ZIP con extensión .xls.
        for inicio in (b'\xd0\xcf\x11\xe0', b'PK\x03\x04'):
            with self.subTest(inicio=inicio):
                validar_archivo_subido(
                    ArchivoFalso('asistencia octubre cix.xls', 241 * 1024, inicio),
                    ('.xls', '.xlsx'))
        # Un .xlsx con firma BIFF sigue siendo inválido.
        with self.assertRaises(ValidationError):
            validar_archivo_subido(
                ArchivoFalso('falso.xlsx', 10, b'\xd0\xcf\x11\xe0'),
                ('.xlsx',), verificar_zip=True)
