# Revisión de manifiestos posteriores

> Para implementar: avanzar con pruebas de vista previa y guardado transaccional antes de activar la interfaz.

## Objetivo

Ofrecer comparación y decisiones individuales en cargas PDF repetidas sin alterar automáticamente la programación ni borrar pasajeros.

## Pasos

- [ ] Probar la vista previa de un PDF nuevo con pasajeros anteriores, ausentes, reemplazos y metadatos distintos; comprobar que no escribe.
- [ ] Añadir en `movil/buses.py` una respuesta estructurada de comparación por asiento y de metadatos del viaje, preservando las validaciones del parser PDF.
- [ ] Probar confirmación con decisiones individuales, corrección manual, unicidad de plaza/boleto e incompatibilidad con pasajero embarcado.
- [ ] Implementar fusión transaccional de pasajeros en un módulo enfocado: volver a leer el PDF, comparar versión de lista anterior y rechazar conflictos posteriores a la vista previa.
- [ ] Añadir controles de comparación a `_manifiesto_pdf.html`, `manifiesto_pdf.js` y `buses_embarque.css`; indicar claramente que las discrepancias de bus/viaje/conductores se corrigen en editar programación.
- [ ] Verificar en navegador escritorio/móvil con datos simulados, ejecutar `movil.test_manifiesto_pdf`, actualizar estáticos y sus variantes `.gz`, recargar Gunicorn sin migraciones y comprobar la respuesta HTTP comprimida.

## Límites

No modificar datos reales, activar cuentas ni emitir notificaciones Android/Firebase durante pruebas. No sustituir el guardado existente hasta que la ruta nueva pase pruebas de errores y conflictos.
