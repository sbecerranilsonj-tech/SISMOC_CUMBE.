"""Asignación de roles del personal desde Administración & Roles.

Solo puede entrar el Administrador del Sistema (o un superusuario). Cambiar
un rol no crea cuentas: las cuentas se crean en Administración de Django o
con `createsuperuser`; aquí solo se asigna el rol de trabajo de cada cuenta.
"""
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from core.models import Usuario


def _es_administrador(usuario):
    return bool(
        getattr(usuario, 'is_active', False)
        and getattr(usuario, 'esta_activo', False)
        and (getattr(usuario, 'is_superuser', False)
             or getattr(usuario, 'rol', None) == Usuario.Rol.ADMINISTRADOR)
    )


@login_required(login_url='login')
@require_http_methods(['GET', 'POST'])
def roles_asignacion(request):
    if not _es_administrador(request.user):
        return HttpResponseForbidden('Solo el Administrador del Sistema puede asignar roles.')

    if request.method == 'POST':
        destino_url = reverse('roles_asignacion')
        usuario_id = request.POST.get('usuario', '').strip()
        rol_nuevo = request.POST.get('rol', '').strip()
        if not usuario_id.isdigit() or rol_nuevo not in Usuario.Rol.values:
            messages.error(request, 'Seleccione una cuenta y uno de los siete roles del sistema.')
            return redirect(destino_url)
        with transaction.atomic():
            objetivo = get_object_or_404(
                get_user_model().objects.select_for_update(), pk=int(usuario_id))
            if objetivo.pk == request.user.pk:
                messages.error(request, 'No puedes cambiar tu propio rol desde esta pantalla.')
                return redirect(destino_url)
            if objetivo.is_superuser:
                messages.error(request, 'Las cuentas superusuario conservan acceso total y su rol no se cambia aquí.')
                return redirect(destino_url)
            if objetivo.rol == rol_nuevo:
                messages.info(request, f'{objetivo.username} ya tiene asignado ese rol.')
                return redirect(destino_url)
            if objetivo.rol == Usuario.Rol.ADMINISTRADOR:
                otros_administradores = (
                    get_user_model().objects.filter(
                        rol=Usuario.Rol.ADMINISTRADOR, is_superuser=False,
                        is_active=True, esta_activo=True,
                    ).exclude(pk=objetivo.pk).count())
                if not otros_administradores:
                    messages.error(
                        request,
                        'Es la única cuenta administradora sin superusuario: '
                        'asigne otro Administrador antes de cambiar este rol.')
                    return redirect(destino_url)
            rol_anterior = objetivo.get_rol_display()
            objetivo.rol = rol_nuevo
            objetivo.save(update_fields=['rol', 'fecha_modificacion'])
        messages.success(
            request,
            f'Rol de {objetivo.username} actualizado: {rol_anterior} → {objetivo.get_rol_display()}.')
        return redirect(destino_url)

    busqueda = request.GET.get('q', '').strip()
    usuarios = get_user_model().objects.select_related('ficha_trabajador').order_by(
        'rol', 'last_name', 'first_name', 'username')
    if busqueda:
        usuarios = usuarios.filter(
            Q(username__icontains=busqueda)
            | Q(first_name__icontains=busqueda)
            | Q(last_name__icontains=busqueda)
            | Q(dni__icontains=busqueda))
    return render(request, 'core/roles.html', {
        'usuarios': usuarios,
        'roles': Usuario.Rol.choices,
        'busqueda': busqueda,
    })
