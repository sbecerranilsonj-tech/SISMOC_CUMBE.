# Manifiesto PDF en Buses y embarque

## Objetivo
Permitir a Boletería cargar el manifiesto PDF de un viaje ya programado, revisar los datos extraídos y añadir pasajeros manualmente sin modificar itinerarios ni embarques verificados. El caso de referencia es la salida 474 del 03/12/2026, 07:00, CDD-197, Chiclayo → Cajamarca.

## Enfoques
- Convertir a Excel antes de cargar: mantiene el importador actual, pero exige transcribir y no comprueba cabecera del viaje. Descartado.
- Importar PDF directamente y adivinar pisos: rápido, pero el documento no indica la división física. Descartado.
- **Elegido:** extraer y validar PDF, presentar vista previa y confirmar piso 1, piso 2 y numeración si el documento no los indica. Conservar la carga Excel y la distribución manual existentes.

## Reglas
- Comparar fecha, hora, placa, origen, destino y ambos conductores del PDF con el viaje seleccionado; ignorar únicamente diferencias de mayúsculas, acentos y orden inequívoco de los nombres. Un dato ausente o contradictorio bloquea la confirmación.
- Validar PDF real, límite de tamaño y páginas; no ejecutar código ni confiar en el nombre del archivo. No almacenar ni versionar documentos personales para realizar una vista previa.
- El PDF de referencia indica capacidad 60, 56 pasajeros y asientos vacíos 34, 38, 58 y 59; nunca rellenar huecos con pasajeros ficticios. Detectar asientos, documentos, boletos, nombres y anotaciones de subida/bajada. Una observación ilegible debe requerir corrección humana.
- Si no hay división por pisos en el documento, la vista previa solicita una sola confirmación; numeración continua 1–60 solo si Boletería la valida. Respetar distribución previa compatible. No modificar datos al previsualizar.
- Al confirmar, revalidar archivo y viaje, usar una transacción y preservar pasajeros verificados y asientos previamente ocupados; reimportar el mismo manifiesto no duplica registros. Informar conflictos sin cambios parciales.
- Permitir alta manual en asiento libre, con boleto o referencia, nombre, documento, origen y destino; permitir puntos de subida/bajada y mantenerlos editables para pendientes. Mantener permisos de Boletería, CSRF y auditoría. No publicar el viaje ni marcarlo como realizado.
- Los archivos PDF reales contienen datos personales; no incorporarlos al repositorio ni a fixtures.

## Fuera de alcance
Cambiar las reglas de programación histórica, alterar el manifiesto original, calcular precios, publicar viajes en la app y modificar itinerarios no seleccionados.
