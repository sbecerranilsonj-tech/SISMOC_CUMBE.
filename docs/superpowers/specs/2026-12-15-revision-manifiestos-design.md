# Revisión de manifiestos posteriores — diseño aprobado

## Intención

Permitir subir más de un PDF para la misma salida programada y comparar el nuevo documento con los datos ya registrados, sin guardar automáticamente ni borrar pasajeros por ausencia en el nuevo PDF.

## Decisiones

- Presentar, por campo, «Registrado antes» y «Nuevo PDF»; marcar coincidencias sin requerir decisión.
- Para cada diferencia de pasajeros, ofrecer conservar anterior, usar PDF nuevo o corregir manualmente. También revisar de forma individual pasajeros que desaparecieron del PDF; el usuario puede conservarlos o descartarlos explícitamente porque podrían haber cancelado o cambiado de fecha.
- Bus, fecha, ruta y conductores se comparan en la revisión, pero se cambian únicamente mediante la edición existente de programación. No actualizar la salida desde el importador de pasajeros.
- Confirmar decisiones en una transacción; impedir la confirmación si el viaje ya cambió, si el PDF ya no coincide con la programación o si algún pasajero afectado está verificado/embarcado.
- No escribir nada durante la vista previa. Conservar el historial de auditoría y no enviar notificaciones Android/Firebase en pruebas locales.

## Alternativas consideradas

- Sustituir silenciosamente toda la lista por el PDF nuevo: descartada porque elimina cancelaciones/cambios de fecha sin una decisión individual.
- Actualizar viaje, bus y conductores en la misma confirmación: descartada; la programación tiene validaciones propias de descanso y asignación.
- Comparar por asiento y seleccionar individualmente los valores finales: elegida, con validación adicional de identidad, boleto y unicidad de plazas para evitar duplicados o conflictos cuando se mueve un pasajero.

## Alcance por implementar

Vista previa con datos existentes y diferencias de metadatos; elección individual de valores para cada asiento discrepante; corrección manual validada; confirmación idempotente con detección de cambios entre previa y guardado; pruebas de cancelación, asiento cambiado, boleto duplicado, pasajero embarcado y PDF cuyo viaje no coincide.
