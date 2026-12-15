"""Crea una base de demostración con datos inventados.

No crea cuentas, documentos ni asistencias de personas reales: nombres
ficticios, DNI reservados (0000000X) y correos en el dominio `.invalid`.
Se niega a ejecutarse sobre una base que ya contiene cuentas ajenas a la demo,
salvo que se indique --force; así no contamina la base de la empresa.

Ejemplo:
    manage.py seed_demo --asistencias
    SISMOC_DEMO_PASSWORD='ClaveDemo2026!' manage.py seed_demo
"""
import os
import secrets
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from asistencia.models import (
    MarcacionBiometrica, ResumenAsistenciaDiaria, Trabajador, TurnoHorario,
)
from core.models import Usuario
from movil.models import Perfil

CUENTAS = [
    {
        'username': 'demo.admin', 'dni': '00000001',
        'first_name': 'Administrador', 'last_name': 'de Demostración',
        'rol': Usuario.Rol.ADMINISTRADOR, 'agencia_sede': 'Sede Demo · TI',
        'is_staff': True, 'is_superuser': True, 'zkteco_user_id': 9001,
    },
    {
        'username': 'demo.gerente', 'dni': '00000002',
        'first_name': 'Gerente', 'last_name': 'de Demostración',
        'rol': Usuario.Rol.GERENTE_GENERAL, 'agencia_sede': 'Sede Demo · Gerencia',
        'is_staff': True, 'zkteco_user_id': 9002,
    },
    {
        'username': 'demo.contadora', 'dni': '00000003',
        'first_name': 'Contadora', 'last_name': 'de Demostración',
        'rol': Usuario.Rol.CONTADORA, 'agencia_sede': 'Sede Demo · Contabilidad',
        'is_staff': True, 'zkteco_user_id': 9003,
        'area': 'Contabilidad', 'sede': 'Sede Demo',
    },
    {
        'username': 'demo.conductor', 'dni': '00000004',
        'first_name': 'Conductor', 'last_name': 'de Demostración',
        'rol': Usuario.Rol.CONDUCTOR, 'agencia_sede': 'Ruta Demo',
        'zkteco_user_id': 9004, 'licencia_conducir': 'Q00000004',
        'categoria_licencia': 'A-IIIc',
        'area': 'Conducción', 'sede': 'Ruta Demo',
    },
    {
        'username': 'demo.embarque', 'dni': '00000005',
        'first_name': 'Embarcador', 'last_name': 'de Demostración',
        'rol': Usuario.Rol.OPERADOR_EMBARQUE, 'agencia_sede': 'Terminal Demo',
        'zkteco_user_id': 9005, 'area': 'Embarque', 'sede': 'Terminal Demo',
    },
    {
        'username': 'demo.boleteria', 'dni': '00000006',
        'first_name': 'Boletera', 'last_name': 'de Demostración',
        'rol': Usuario.Rol.BOLETERIA, 'agencia_sede': 'Boletería Demo',
        'zkteco_user_id': 9006, 'area': 'Ventas', 'sede': 'Boletería Demo',
    },
    {
        'username': 'demo.personal', 'dni': '00000007',
        'first_name': 'Personal', 'last_name': 'de Demostración',
        'rol': Usuario.Rol.ADMINISTRATIVO, 'agencia_sede': 'Oficina Demo',
        'zkteco_user_id': 9007, 'area': 'Administración', 'sede': 'Oficina Demo',
    },
]
NOMBRES = [c['username'] for c in CUENTAS]
TURNOS = [
    ('Administrativo de demostración', dict(
        hora_entrada=time(8, 0), hora_salida=time(18, 0),
        tolerancia_minutos=15, hora_inicio_refrigerio=time(13, 0),
        hora_fin_refrigerio=time(14, 0), es_para_conductores=False)),
    ('Boletería de demostración', dict(
        hora_entrada=time(6, 0), hora_salida=time(14, 30),
        tolerancia_minutos=10, es_para_conductores=False)),
    ('Ruta de demostración', dict(
        hora_entrada=time(7, 0), hora_salida=time(21, 0),
        tolerancia_minutos=30, es_para_conductores=True)),
]


class Command(BaseCommand):
    help = ('Crea cuentas, fichas y asistencias ficticias para demostrar SISMOC. '
            'No usa datos de personas reales.')

    def add_arguments(self, parser):
        parser.add_argument(
            '--asistencias', action='store_true',
            help='Genera también una semana de marcaciones y resúmenes ficticios.')
        parser.add_argument(
            '--reset-passwords', action='store_true',
            help='Asigna una contraseña nueva a las cuentas demo existentes.')
        parser.add_argument(
            '--force', action='store_true',
            help='Permite ejecutar aunque la base tenga cuentas ajenas a la demo.')

    @transaction.atomic
    def handle(self, *args, **options):
        self._proteger_base(force=options['force'])

        password = os.getenv('SISMOC_DEMO_PASSWORD', '').strip()
        if password and len(password) < 12:
            raise CommandError('SISMOC_DEMO_PASSWORD debe tener al menos 12 caracteres.')
        if not password:
            password = secrets.token_urlsafe(12)

        turno_administrativo, turno_boleteria, turno_ruta = self._turnos()
        turnos = {
            'demo.contadora': turno_administrativo,
            'demo.gerente': turno_administrativo,
            'demo.admin': turno_administrativo,
            'demo.personal': turno_administrativo,
            'demo.boleteria': turno_boleteria,
            'demo.conductor': turno_ruta,
            'demo.embarque': turno_ruta,
        }

        nuevas, existentes = [], []
        usuarios = {}
        for datos in CUENTAS:
            creado, usuario = self._cuenta(datos, turnos[datos['username']],
                                           password, options['reset_passwords'])
            usuarios[datos['username']] = usuario
            (nuevas if creado else existentes).append(usuario.username)

        fichas = self._fichas(usuarios)

        if options['asistencias']:
            self._asistencias(usuarios, fichas)

        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS('Base de demostración lista:'))
        for datos in CUENTAS:
            self.stdout.write(
                f"  {datos['username']:<16} {datos['rol']:<18} "
                f"{datos['first_name']} {datos['last_name']}")
        self.stdout.write(f'  Cuentas nuevas: {len(nuevas)} · ya existían: {len(existentes)}')
        if nuevas or options['reset_passwords']:
            self.stdout.write(self.style.WARNING(
                f'Contraseña de la demo: {password}'))
            self.stdout.write('  Guárdela ahora: no se vuelve a mostrar.')
        else:
            self.stdout.write('  Las contraseñas existentes no se modificaron.')
        self.stdout.write(self.style.WARNING(
            'Solo para demostración: no use estas cuentas con datos reales.'))

    def _proteger_base(self, force):
        """Evita poblar con datos ficticios una base que ya tiene personal real."""
        ajenas = (Usuario.objects.exclude(username__in=NOMBRES)
                  .exclude(username=os.getenv('BOOTSTRAP_ADMIN_USERNAME', ''))
                  .values_list('username', flat=True)[:5])
        ajenas = list(ajenas)
        if ajenas and not force:
            raise CommandError(
                'La base ya tiene cuentas ajenas a la demo '
                f'({", ".join(ajenas)}). No se modificó nada. '
                'Use una base de prueba o repita con --force si es una base desechable.')

    def _turnos(self):
        creados = []
        for nombre, valores in TURNOS:
            turno, _ = TurnoHorario.objects.get_or_create(
                nombre=nombre, defaults={**valores, 'activo': True})
            creados.append(turno)
        return creados

    def _cuenta(self, datos, turno, password, reset):
        usuario = Usuario.objects.filter(username=datos['username']).first()
        creado = usuario is None
        if not creado and not (usuario.email or '').endswith('@demo.invalid'):
            raise CommandError(
                f'La cuenta {datos["username"]} ya existe y no es de la demo. '
                'No se modificó nada; use otra base.')
        if creado:
            usuario = Usuario(
                username=datos['username'],
                dni=datos['dni'],
                email=f"{datos['username']}@demo.invalid",
                first_name=datos['first_name'],
                last_name=datos['last_name'],
                rol=datos['rol'],
                agencia_sede=datos['agencia_sede'],
                licencia_conducir=datos.get('licencia_conducir'),
                categoria_licencia=datos.get('categoria_licencia'),
                zkteco_user_id=datos['zkteco_user_id'],
                is_staff=datos.get('is_staff', False),
                is_superuser=datos.get('is_superuser', False),
                turno=turno,
            )
        if creado or reset:
            usuario.set_password(password)
        usuario.save()
        return creado, usuario

    def _fichas(self, usuarios):
        """Ficha de trabajador y perfil móvil para los roles operativos."""
        fichas = {}
        for datos in CUENTAS:
            if not datos.get('area'):
                continue
            usuario = usuarios[datos['username']]
            ficha, _ = Trabajador.objects.get_or_create(
                dni=datos['dni'],
                defaults={
                    'nombre_completo': f"{datos['first_name']} {datos['last_name']}",
                    'nombres': datos['first_name'],
                    'apellido_paterno': 'Demostración',
                    'apellido_materno': '',
                    'area': datos['area'],
                    'sede': datos['sede'],
                    'usuario': usuario,
                })
            if ficha.usuario_id is None:
                ficha.usuario = usuario
                ficha.save(update_fields=['usuario'])
            Perfil.objects.get_or_create(usuario=usuario, defaults={'trabajador': ficha})
            fichas[datos['username']] = ficha
        return fichas

    def _asistencias(self, usuarios, fichas):
        """Una semana ficticia: jornadas normales, una tardanza y horas extras."""
        hoy = timezone.localdate()
        for atras in range(6, -1, -1):
            dia = hoy - timedelta(days=atras)
            if dia.weekday() == 6:  # domingo
                continue
            self._jornada(usuarios['demo.personal'], fichas.get('demo.personal'), dia,
                          entrada=time(8, 5), salida=time(18, 0),
                          tardanza=28 if atras == 1 else 0)
            self._jornada(usuarios['demo.contadora'], fichas.get('demo.contadora'), dia,
                          entrada=time(7, 58), salida=time(19, 30),
                          extras=Decimal('2.50'), verificado=False)
            self._jornada(usuarios['demo.conductor'], fichas.get('demo.conductor'), dia,
                          entrada=time(6, 45), salida=time(20, 15),
                          extras=Decimal('0.00'), verificado=True,
                          observacion='Ruta de demostración, vuelta doble')
        self._marcacion(usuarios['demo.personal'], hoy, time(8, 5))

    def _jornada(self, usuario, ficha, dia, entrada, salida, tardanza=0,
                 extras=Decimal('0.00'), verificado=True, observacion=''):
        estado = (ResumenAsistenciaDiaria.EstadoAsistencia.TARDANZA if tardanza
                  else ResumenAsistenciaDiaria.EstadoAsistencia.ASISTIO)
        horas = Decimal('8.00') + extras
        ResumenAsistenciaDiaria.objects.update_or_create(
            usuario=usuario, fecha=dia,
            defaults={
                'trabajador': ficha,
                'primera_entrada': entrada,
                'ultima_salida': salida,
                'minutos_tardanza': tardanza,
                'horas_trabajadas': horas,
                'horas_extras_25': extras,
                'horas_extras_35': Decimal('0.00'),
                'horas_nocturnas': Decimal('0.00'),
                'vueltas_codigo': '0',
                'total_vueltas_num': 0,
                'estado': estado,
                'verificado_contabilidad': verificado,
                'observaciones': observacion or 'Jornada ficticia de demostración',
            })

    def _marcacion(self, usuario, dia, hora):
        momento = timezone.make_aware(datetime.combine(dia, hora))
        MarcacionBiometrica.objects.get_or_create(
            dni=usuario.dni, fecha_hora=momento,
            defaults={
                'usuario': usuario,
                'nombre_empleado': f'{usuario.first_name} {usuario.last_name}',
                'tipo_evento': MarcacionBiometrica.TipoEvento.ENTRADA,
                'origen': MarcacionBiometrica.OrigenMarcacion.ZKTECO_EN_LINEA,
                'dispositivo_ip': '127.0.0.1',
            })
