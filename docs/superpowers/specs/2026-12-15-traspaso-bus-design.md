# Traspaso de pasajeros entre buses

## Intención

Cuando un bus se malogra u ocurre otro motivo de transbordo, permitir registrar cuál bus recogió a los pasajeros y reconocer viaje completo a los conductores de los dos buses. Dar claridad a la persona que confirma la salida sin duplicar pasajeros ni ocultar lo ocurrido.

## Propuesta de interfaz aprobada

Separar estado, datos del viaje y decisión en el popup. Ofrecer «Salió normalmente», «Se canceló» y «Traspasó pasajeros». En la tercera opción, seleccionar otra salida programada **o** registrar el bus y ambos conductores de apoyo, además de motivo y lugar; mostrar que ambas parejas reciben viaje completo y que el registro de pasajeros sigue siendo uno solo.

## Reglas y límites

- Mantener el reporte importado original; guardar el traspaso como decisión rastreable y reversible por persona autorizada.
- Un mismo conductor no recibe dos trayectos por el mismo servicio. Si el bus de apoyo ya tiene una salida propia reconocida para ese mismo servicio, no volver a contarla.
- Validar que sean distintos buses y conductores, fechas y permisos; no inventar pasajeros ni una salida del Excel.
- La placa de apoyo se selecciona únicamente entre placas de salidas validadas existentes, como en la programación manual; nunca se escribe libremente.
- El reconocimiento de trayectos y pago depende del control actual de conductores (`Salida.cuenta_para_control` y `conductores/services.py`); requiere pruebas antes de habilitarlo.
- No aplicar migraciones en la base real, activar cuentas ni emitir avisos Android/Firebase sin autorización separada.

## Alternativas

- Marcar ambas salidas como «Realizado»: no conserva la relación y puede duplicar el mismo servicio.
- Reemplazar el bus original por el de apoyo: pierde a la pareja original, a la que también se paga.
- **Elegida:** registrar un vínculo auditable con dos parejas, una sola lista de pasajeros y cómputo explícito para ambas.

## Pendiente de confirmar

Si el apoyo ya tenía una salida programada distinta con pasajeros propios, el sistema debe impedir vincularla como si fuera el mismo servicio, salvo que la persona confirme que aquella salida era realmente el rescate; no fusionar ni eliminar pasajeros automáticamente.
