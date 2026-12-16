# Revisión de cabecera del manifiesto — diseño

## Objetivo
En la carga PDF, elegir para cada discrepancia de cabecera si se conserva el dato programado o se usa el del PDF, sin permitir alteraciones inadvertidas de viajes importados, iniciados o verificados. El diseño visual fue aprobado en la vista previa de la conversación.

## Alcance y restricciones
- Solo programaciones manuales todavía editables; viajes importados conservan la cabecera validada y muestran el motivo del bloqueo.
- Se elige por campo entre registrado y PDF (placa, fecha, hora, origen, destino y pareja de conductores). La elección no escribe nada hasta confirmar.
- Las elecciones que cambian la salida pasan por las mismas validaciones de `programacion_manual.editar`: conductor y placa registrados, no duplicados ni ocupados, fecha editable y descanso/publicación. No inventar fichas de conductores ni reemplazar datos de itinerarios importados.
- Las decisiones de pasajeros existentes y las restricciones de embarques verificados permanecen intactas. La comparación debe revalidarse en servidor durante el guardado bajo transacción y bloqueo de salida; no confiar en la previsualización ni en campos manipulables del formulario.
- Los dos PDF de prueba de 16/12/2026 contienen 56 pasajeros cada uno; la versión anterior tenía solo 18, por eso aparecían 38 asientos libres.

## Enfoques considerados
- **Elegido: reutilizar la edición manual validada y ofrecer selección por campo en la revisión.** Evita duplicar reglas y conserva auditoría.
- Editar aparte y volver a cargar el PDF: seguro, pero no cumple la elección dentro de la revisión.
- Sobrescribir la programación directamente con el PDF: descartado porque ignora cruces, descanso y la fuente validada.

## Pendiente
Implementar y probar el flujo de selección, incluida la protección frente a archivos diferentes entre previa y confirmación; no desplegar sin pruebas y verificación.
