# Importación de asistencia compatible con Vercel — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Procesar cargas de asistencia en Vercel sin hilos y sin fingir progreso.

**Architecture:** Seleccionar por entorno en la vista. Reusar la rama transaccional JSON existente y adaptar el cliente para JSON o NDJSON; el streaming local sigue intacto.

**Tech Stack:** Django 5.1, JavaScript, unittest.

**Spec:** `docs/superpowers/specs/2026-12-15-importacion-vercel-design.md`

## Global Constraints
- No migrar datos reales, desplegar, activar cuentas ni notificaciones.
- Mantener el flujo local y la validación de permisos y archivos.

## Review Focus
- Archivo inválido: 400 y ningún cambio.
- Permiso revocado: 403 antes de procesar.
- Error durante persistencia: rollback.
- Respuesta JSON satisfactoria: pantalla muestra enlace al resultado.
- Respuesta NDJSON local: conserva progreso real.

---

### Task 1: Respuesta transaccional en Vercel

**Files:** `asistencia/views.py`, `asistencia/test_progreso_importacion.py`.

**Interfaces:** La vista `importar_excel_web(request)` responde JSON en Vercel aunque el formulario envíe `progreso=si`, y NDJSON en local.

- [x] Escribir prueba que simula `VERCEL=1` y comprueba JSON, importación persistida y sin streaming.
- [x] Ejecutar la prueba y confirmar que falla.
- [x] Limitar el streaming a entornos fuera de Vercel reutilizando la rama JSON.
- [x] Ejecutar las pruebas y confirmar que pasan.

### Task 2: Pantalla de espera honesta

**Files:** `static/importacion_progreso.js`, `asistencia/test_progreso_importacion.py`.

**Interfaces:** La misma carga acepta JSON completado o NDJSON; espera indeterminada antes de recibir la respuesta.

- [x] Añadir prueba de contrato de contenido y error.
- [x] Ajustar el cliente para detectar JSON y llamar `avanzar({tipo:'completado', resultado})`; dejar NDJSON como está.
- [x] Ejecutar pruebas y comprobar sintaxis JavaScript.

### Task 3: Verificación

- [x] Ejecutar pruebas de asistencia, `manage.py check`, `git diff --check`. La suite amplia aún tiene 16 fallos y 6 errores ajenos a esta adaptación; la prueba enfocada pasa.
- [x] Registrar restricciones: timeout, límites de subida y sin despliegue.

### Task 4: Entrada de Django en Vercel

**Files:** `config/settings.py`, `.vercelignore`, `vercel.json`, `.python-version`, `.env.vercel.example`, `core/test_settings_vercel.py`, `docs/despliegue_vercel.md`.

**Interfaces:** Con `VERCEL=1`, los dominios de Vercel entran en `ALLOWED_HOSTS` y CSRF, se fuerza HTTPS y `DATA_DIR` apunta a `/tmp`. El despliegue excluye base local, respaldos, documentos privados y dependencias.

- [x] Agregar dominios automáticos, HTTPS y directorio temporal solo cuando `VERCEL=1`.
- [x] Excluir del paquete los archivos que no deben publicarse.
- [x] Escribir prueba en subproceso que verifica hosts, CSRF, HTTPS, PostgreSQL y `/tmp`.
- [x] Ejecutar 11 pruebas enfocadas, `manage.py check` y `collectstatic --dry-run` con entorno Vercel simulado: todo pasa.
- [x] Verificar PostgreSQL 15 desechable: 52 migraciones aplicadas, 108 pruebas de bancos/conductores y 20 de importación de asistencia, todas OK; smoke HTTP en modo producción con estáticos y dominio Vercel.
- [x] Suite completa en PostgreSQL (652 pruebas) en verde tras corregir fallos preexistentes; `seed_demo` verificado (7 cuentas ficticias, idempotente, con guardián anti-datos-reales); agente del huellero existente verificado por HTTP (403 sin token, 200 con token) y caché Redis opcional vía `REDIS_URL` (§11 de `docs/despliegue_vercel.md`).
- [x] Documentar el límite legal Hobby (no comercial), límites técnicos, migraciones y costos en `docs/despliegue_vercel.md`.

**Pendiente de autorización:** crear el proyecto Supabase de prueba, aplicar migraciones allí, desplegar y probar los flujos con datos ficticios.
