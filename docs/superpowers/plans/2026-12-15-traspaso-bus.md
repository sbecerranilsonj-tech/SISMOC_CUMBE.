# Traspaso entre buses — plan de implementación

**Objetivo:** Registrar un servicio realizado por dos buses tras un transbordo, reconocer viaje completo a ambas parejas de conductores y mantener un solo conjunto de pasajeros.

**Arquitectura:** Guardar el traspaso como evento auditado vinculado a la salida original: salida de apoyo existente o bus y dos conductores registrados expresamente. Integrar ese evento en el cálculo del control de cada conductor sin duplicar salidas ni pasajeros. No modificar el reporte Excel original.

**Restricciones:** No aplicar migraciones en PostgreSQL ni alterar datos reales durante pruebas. No enviar notificaciones Android/Firebase. No considerar un viaje de apoyo ya contado como segundo trayecto adicional de sus mismos conductores.

## Pasos

- [ ] Probar el modelo del evento, permisos y reversión: conductor original y de apoyo cobran el viaje completo; un mismo conductor no cuenta dos veces el mismo servicio; un apoyo con salida ya contada no se duplica; un apoyo registrado manualmente no necesita una salida falsa.
- [ ] Implementar persistencia del evento y sus relaciones con integridad y auditoría; permitir revisar/revertir decisiones sin borrar el reporte de origen.
- [ ] Integrar traspasos en `conductores/services.py` y totales derivados: contar para ambas parejas de conductores, sin crear pasajeros extra ni duplicar el servicio original al contar salidas existentes.
- [ ] Añadir al controlador `conductores/views.py` la validación de bus/pareja de apoyo, motivo y lugar; rechazar coincidencias consigo mismo, cancelaciones y conflictos con situaciones de los conductores.
- [ ] Rediseñar popup de `templates/conductores/detalle_viajes_dia.html` usando `static/conductores_revision.css` para presentar tres decisiones, ambas modalidades de apoyo y efecto en el pago, con navegación móvil y accesibilidad.
- [ ] Ejecutar pruebas de conductores, inspeccionar la interfaz a tamaños escritorio/móvil, verificar `git diff --check` y no habilitar guardados de traspaso si falta desplegar una migración expresamente autorizada.
