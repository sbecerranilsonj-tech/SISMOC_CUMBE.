# Manifiesto PDF Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Cargar manifiestos PDF de viajes existentes con comparación, vista previa, confirmación de distribución y alta manual de pasajeros.

**Architecture:** Extraer un modelo de manifiesto del PDF en un módulo puro; validar cabecera y filas frente al viaje antes de persistir. La vista previa no escribe; la confirmación revalida y reutiliza el contrato de importación de pasajeros, con transacción y auditoría. La plantilla y la vista actuales de Buses conservan Excel y permisos.

**Tech Stack:** Django, pdfplumber 0.11.11, PostgreSQL/SQLite en pruebas, plantillas HTML y JavaScript actuales.

**Spec:** `docs/superpowers/specs/2026-12-05-manifiesto-pdf-design.md`

## Global Constraints
- Sin subir ni versionar el PDF real ni datos personales de pasajeros.
- No publicar ni finalizar el viaje histórico; no modificar otras salidas.
- Sin dependencias nuevas: usar pdfplumber existente.
- Mantener importador Excel, permisos, protección de embarques, CSRF y auditoría.

## Review Focus
- PDF con cabecera discordante o incompleta: rechazar sin cambios.
- Asientos repetidos o fuera de capacidad, capacidad/ocupación incoherentes: rechazar sin cambios.
- Nombres de conductores reordenados o con acentos: permitir solo correspondencia inequívoca.
- Texto dañado en notas: advertir y requerir corrección, nunca persistir caracteres de reemplazo.
- Reimportación y pasajeros verificados: no duplicar ni sobrescribir cambios verificados.

---

### Task 1: Lectura y validación del PDF

**Files:** Create `movil/manifiesto_pdf.py`; Test `movil/test_manifiesto_pdf.py`.

**Interfaces:** `leer_manifiesto_pdf(archivo) -> dict` devuelve `fecha`, `hora`, `bus`, `origen`, `destino`, `conductores`, `capacidad`, `pasajeros` y advertencias; `comparar_manifiesto(manifiesto, salida) -> None` lanza `Problema` ante diferencias.

- [x] Escribir pruebas con un PDF sintético sin datos reales y una prueba local temporal con el PDF externo: cabecera correcta, 56 filas, cuatro huecos, puntos y aviso de carácter dañado; errores de formato, capacidad, duplicados y cabecera.
- [x] Ejecutar las pruebas y confirmar falla inicial.
- [x] Implementar lectura acotada, extracción y comparación estricta sin transcribir datos reales a fixtures.
- [x] Ejecutar pruebas y confirmar que pasan.

### Task 2: Vista previa y confirmación de importación

**Files:** Modify `movil/buses.py`, `movil/pasajeros_excel.py`, `templates/movil/buses.html`, `static/buses_embarque.js`, `static/buses_embarque.css`; Test `movil/test_manifiesto_pdf.py`.

**Interfaces:** `importar_manifiesto_pdf(operacion_id, archivo, distribucion, actor) -> (nuevos, actualizados)`; selección y envío usan el mismo formulario de Buses, con paso de vista previa sin escrituras.

- [x] Probar que vista previa no cambia DB y que mismatch, piso inválido o asiento ocupado revierte toda confirmación; Excel sigue funcionando.
- [x] Ejecutar prueba roja.
- [x] Implementar POST de vista previa, confirmación que revalida el PDF y distribución, y sincronización segura de filas; visualizar aviso de datos dudosos y piso pendiente.
- [x] Ejecutar pruebas de Buses y PDF.

### Task 3: Alta manual y verificación

**Files:** Modify `movil/buses.py`, `templates/movil/buses.html`, `static/buses_embarque.js`, `static/buses_embarque.css`; Test `movil/test_manifiesto_pdf.py`.

**Interfaces:** Acción POST `pasajero_manual` para el asiento y piso elegidos, con referencia, nombre, documento, origen/destino y puntos de embarque/desembarque.

- [x] Probar alta en plaza libre, rechazo de plaza ocupada y permisos, conservación de pasajeros verificados y campos de subida/bajada.
- [x] Ejecutar prueba roja; implementar usando `Pasajero.full_clean()` y auditoría dentro de transacción.
- [ ] Revisar visualmente Buses con sesión autenticada en escritorio y móvil (no disponible en el navegador automatizado de esta sesión).
- [x] Ejecutar pruebas dirigidas, `git diff --check` y detector Impeccable; comprobar PDF externo solo en lectura.
- [x] No subir código ni cargar pasajeros reales sin nueva indicación del usuario.
