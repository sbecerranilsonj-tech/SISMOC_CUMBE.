# Comisiones en la app y avisos Android

## Intención
Reemplazar los mensajes genéricos de Inicio por comisiones programadas y vigentes, con fecha, hora y motivo. Avisar al trabajador al autorizar una comisión sin publicar datos sensibles en la pantalla bloqueada.

## Enfoques
- Solo campana interna: sencillo, pero no avisa con la app cerrada; descartado por petición del usuario.
- Consulta periódica desde Android: no garantiza aviso inmediato con la app cerrada y consume batería; descartado.
- Firebase Cloud Messaging más campana interna: considerado inicialmente, pero descartado por el usuario mientras realiza pruebas locales.

## Alcance
- El backend devuelve exclusivamente las comisiones propias presentes y futuras; crea un aviso interno al autorizar. Mantiene `comision_actual` y la exención de GPS solo durante el intervalo vigente.
- Inicio muestra una tarjeta por comisión con estado, intervalo y motivo. Se retiran los textos genéricos sobre GPS/hora y la frase «Comisión vigente: puedes marcar sin ubicación».
- No implementar Firebase ni notificaciones Android durante las pruebas locales; la campana interna y la tarjeta bastan.
- No activar cuentas reales ni reinstalar APK sobre emuladores con datos sin aprobación específica.
