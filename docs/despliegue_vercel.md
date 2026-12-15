# Despliegue de SISMOC en Vercel + Supabase

Guía de preparación. No reemplaza una prueba completa con datos ficticios ni autoriza
migrar datos reales.

## 1. Requisito legal antes de publicar

Los Términos de Servicio de Vercel (sección 4) limitan el plan **Hobby** a uso
**personal o no comercial**. SISMOC es un sistema operativo de Transportes El Cumbe,
así que su uso en producción es comercial y requiere **Vercel Pro** (USD 20/mes por
asiento que despliega, con USD 20 de consumo incluido).

- **Hobby**: solo demostraciones y pruebas con datos ficticios. Vercel puede pausar el
  proyecto o retirarlo sin aviso.
- **Pro**: uso comercial, hasta 800 s por función y 4 GB de memoria.
- Supabase **no** tiene esa restricción: su plan Free puede usarse en un negocio, con
  500 MB de base, 2 proyectos activos y pausa tras una semana sin actividad.

## 2. Cómo queda SISMOC en Vercel

- Vercel detecta `manage.py` y carga `config.wsgi:application` como una sola Function.
- `collectstatic` lo ejecuta Vercel; los estáticos se sirven desde su CDN.
- El paquete actual pesa ~12 MB de archivos versionados (9.6 MB en `static/`), muy por
  debajo del límite de 500 MB para Python.
- `DATA_DIR=/tmp`: el resto del paquete es de solo lectura. `/tmp` es temporal y se
  pierde entre instancias.
- Los originales de Excel/PDF ya no se guardan; solo se conservan los datos extraídos.
- La importación de asistencia no usa hilos en Vercel: responde JSON al terminar.
- El agente del huellero sigue en la red local. Vercel no puede alcanzar una IP privada;
  el agente debe enviar los datos a la URL pública.

## 3. Límites que condicionan el uso

| Límite | Valor | Efecto en SISMOC |
| --- | --- | --- |
| Cuerpo de la petición | 4.5 MB | Un Excel mayor responde 413. Medir los Excel reales por sede. |
| Duración | 300 s (Hobby) / 800 s (Pro) | Una importación más larga responde 504 y se revierte. |
| Memoria | 2 GB (4 GB en Pro) | Pandas debe procesar una sede a la vez. |
| Respuesta | 4.5 MB salvo streaming | Las exportaciones Excel se descargan como archivo; vigilar su tamaño. |
| Sistema de archivos | Solo `/tmp`, efímero | No hay archivos persistentes ni fotos. |
| Conexiones a base | Según el pooler | Usar Session Pooler y `conn_max_age=60` ya configurado. |
| Registros | 1 hora (Hobby) / 1 día (Pro) | Para depurar, revisar justo después del fallo. |

## 4. Base de datos de prueba

1. Crear un proyecto Supabase **separado** del que se usaría en producción.
2. Copiar la cadena de conexión del **Session Pooler** (puerto 5432). Si se usa el
   Transaction Pooler (6543), SISMOC funciona porque no usa cursores del servidor.
3. Guardar la cadena solo como variable privada; no escribirla en el repositorio.

## 5. Migraciones y administrador (desde el equipo local)

Con la cadena de la base de prueba en `DATABASE_URL`, ejecutar en PowerShell:

```powershell
$env:DATABASE_URL = 'postgresql://...'
$env:DEBUG = 'False'
.\venv\Scripts\python.exe manage.py migrate --noinput
.\venv\Scripts\python.exe manage.py bootstrap_admin
```

`bootstrap_admin` toma `BOOTSTRAP_ADMIN_USERNAME`, `BOOTSTRAP_ADMIN_PASSWORD` (mínimo 12
caracteres) y `BOOTSTRAP_ADMIN_EMAIL`. Retirar la contraseña del entorno al terminar.
Vercel no ejecuta migraciones al desplegar: se aplican a mano, una vez por cambio.

Antes de elegir Supabase Free, medir la base real (consulta de solo lectura):

```sql
SELECT pg_database_size(current_database()) / 1024 / 1024 AS mb;
```

## 6. Variables en Vercel

Copiar los nombres de `.env.vercel.example` en Project > Settings > Environment
Variables. Como mínimo: `DEBUG=False`, `SECRET_KEY`, `JWT_SIGNING_KEY`,
`DATABASE_URL` y `DATA_DIR=/tmp`. Generar secretos nuevos:

```powershell
.\venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(64))"
```

Vercel agrega `VERCEL_URL` y `VERCEL_PROJECT_PRODUCTION_URL`; SISMOC los usa para
`ALLOWED_HOSTS` y CSRF. Un dominio propio se agrega sin `https://` en `ALLOWED_HOSTS`
y con `https://` en `CSRF_TRUSTED_ORIGINS`.

## 7. Publicación y comprobación

1. Subir el repositorio a un repositorio **personal** (Hobby no conecta repositorios de
   organizaciones) o desplegar con `vercel`.
2. Confirmar en el registro de compilación que `collectstatic` termina y que la Function
   carga `config.wsgi`.
3. Abrir `/health/` (debe responder `ok`) y luego iniciar sesión.
4. Probar con datos ficticios: carga de asistencia, banco, itinerarios, exportaciones y
   el panel móvil.
5. Revisar los registros de la Function ante cualquier 413, 504 o error de base.

## 8. Pendiente antes de publicar de verdad

- Medir tamaño de los Excel y de la base real.
- Probar todos los flujos con datos ficticios en la base de prueba (crear esa base en
  Supabase y desplegar la demo requiere las cuentas del usuario).
- Decidir plan: Vercel Pro + Supabase Free/Pro, o volver a un servidor con disco
  persistente si los límites anteriores no alcanzan.
- Respaldar la base real y acordar una ventana antes de migrar datos.

## 9. Verificación local ya realizada

El 15/12/2026 se creó un PostgreSQL 15 desechable en Docker (puerto 55432, contenedor
aparte de la base real) y se comprobó:

- Las 69 migraciones (51 del proyecto y 18 de Django) se aplican sin error.
- 108 pruebas de `bancos` y `conductores`: OK.
- 20 pruebas de importación de asistencia (`test_progreso_importacion` y
  `test_importacion`): OK.
- En modo producción simulado (`DEBUG=False`, `VERCEL=1`): `/health/` responde 200,
  `/login/` responde 200, `/static/app.css` se sirve por WhiteNoise (200) y `/`
  redirige a login. Con el dominio de Vercel y `X-Forwarded-Proto: https` no hay
  redirección indebida.
- La configuración de Vercel pasa `manage.py check` y `collectstatic --dry-run`.
- Suite completa sobre PostgreSQL: `asistencia` 334/334 OK y `core`, `bancos`,
  `conductores` y `movil` 318/318 OK (652 en total).
- Demo HTTP con `seed_demo --asistencias` en modo producción simulado: login real de
  `demo.contadora`, panel contable visible, y módulos `/`, asistencia, huellero,
  `/movil/`, `/bancos/` y `/conductores/control/` en 200.
- Despliegue real de demostración (15/12/2026): proyecto Vercel `sismoc-demo` en la
  cuenta personal Hobby, base Supabase Free `sismoc-demo` (sa-east-1) con migraciones
  y `seed_demo --asistencias` aplicados. URL: <https://sismoc-demo.vercel.app>.
  Verificado: `/health/` responde `ok`, login de `demo.contadora` por HTTPS real y
  panel contable visible. Solo demo: Hobby no permite uso comercial.
- Decisión del usuario (15/12/2026): seguir en Hobby **solo para pruebas durante unos
  meses** con datos ficticios; la empresa decidirá después si paga Vercel Pro
  (USD 20/mes) o un VPS. Mientras tanto no se migrarán datos reales a la demo.
- Rendimiento del filtro de asistencia (15/12/2026): con Session Pooler tardaba
  3.7–7.1 s por rango; al fijar la región `gru1` en `vercel.json` y cambiar
  `DATABASE_URL` al **Transaction Pooler (6543)**, bajó a 0.7–1.6 s por rango.

Fallos preexistentes detectados y corregidos el 15/12/2026 (no los introdujo esta
adaptación): `puede_gestionar` rompía con usuarios simulados sin `is_active`;
`test_prototipos` necesitaba ese mismo endurecimiento; `test_deployment.test_media...`
cerraba la conexión dentro de una transacción de prueba en PostgreSQL (ahora es
`TransactionTestCase`); el panel móvil ordenaba solicitudes con igual `creado` sin
desempate; y la suite de `asistencia` acumulaba 16 fallos y 6 errores (contexto rápido
de detalle sin `total_jornadas`, extras negativas con base automática, N+1 de
descansos/reglas en el envío mensual — 83 consultas, ahora acotadas —, bloque de
resultado de aprobación conjunta no renderizado y pruebas desactualizadas frente a la
base contable automática y al tour guiado). La suite completa paso a verde (ver abajo).

## 10. Datos de demostración: usar `seed_demo`, nunca `seed_sismoc`

`seed_sismoc` crea cuentas con **nombres, DNI y correos reales** de personas de la
empresa, así que no debe ejecutarse en la base de prueba. Para la demo existe
`seed_demo`: crea las siete cuentas ficticias (`demo.*`, DNI `0000000X`, correos
`@demo.invalid`), sus fichas y perfiles, y opcionalmente una semana de asistencias
inventadas. Se niega a correr sobre una base con cuentas ajenas a la demo salvo
`--force`.

```powershell
$env:SISMOC_DEMO_PASSWORD = 'ClaveDemo2026!'
.\venv\Scripts\python.exe manage.py seed_demo --asistencias
```

Verificado el 15/12/2026 sobre la base desechable: 7 cuentas, 18 jornadas ficticias,
segunda ejecución idempotente (no reinicia contraseñas) y rechazo explícito al existir
una cuenta real.

## 11. Agente del huellero en la nube

El agente ya existe (`herramientas/agente_huellero/agente.py`, ver su README): corre en
la PC de la sede, lee el MB360 por TCP/IP y envía las marcas por HTTPS a
`/asistencia/huellero/agente/reportar/` con `HUELLERO_AGENT_TOKEN` (Bearer) y
`X-Agente-Id`. El servidor valida el token, toma sede e IP de `HUELLERO_AGENTES` (nunca
del cuerpo), deduplica por huella `serie:UID` e identifica a la persona por nombre.
Comprobado con la demo: sin token responde 403; con token, comando y reporte responden
200. En Vercel hay que definir `HUELLERO_AGENT_TOKEN` y `HUELLERO_AGENTES`.

La salvedad es la caché: el estado del agente y los comandos «Probar conexión» viven en
la caché de Django. Sin `REDIS_URL` es local a cada instancia de la Function y
desaparece entre invocaciones (las marcas persisten en la base, no dependen de la
caché). Con `REDIS_URL` (p. ej. Upstash, capa gratuita) la caché se comparte; si Redis
falla, SISMOC degrada a «sin caché» en vez de romper.
