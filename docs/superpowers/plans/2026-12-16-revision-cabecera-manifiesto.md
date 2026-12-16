# Selección de cabecera del manifiesto Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Permitir elegir por campo qué cabecera conservar al cargar pasajeros desde PDF en viajes manuales editables.

**Architecture:** La previa expone diferencias y opciones; el guardado vuelve a leer el PDF y resuelve decisiones en servidor, bloquea la salida y aplica cambios únicamente a través de la edición manual existente antes de guardar pasajeros. La comparación final debe coincidir; cualquier fallo revierte la transacción.

**Tech Stack:** Django, JavaScript sin framework, pdfplumber, pruebas Django.

**Spec:** `docs/superpowers/specs/2026-12-16-revision-cabecera-manifiesto-design.md`

## Global Constraints
- Solo programaciones manuales editables; ninguna escritura en viajes importados o iniciados.
- Conservar reglas de autorización, descansos, cruces, pasajeros verificados y auditoría.
- No confiar en datos de la previa: validar la versión de la salida y el PDF en confirmación.
- No publicar hasta pasar pruebas.

## Review Focus
- PDF cambiado después de la previa: rechazar sin modificar la salida.
- Conductor del PDF sin ficha inequívoca: rechazar sin alterar pasajeros.
- Placa usada por otro viaje o descanso insuficiente: rechazar y revertir todo.
- Importación validada o salida iniciada: mantener comparación de solo lectura.
- Fecha, hora, ruta o capacidad discordantes: resolver solo los campos elegidos y validar el resultado.

---

### Task 1: Selección segura de cabecera en servidor

**Files:**
- Modify: `movil/revision_manifiesto.py`
- Modify: `movil/buses.py`
- Test: `movil/test_manifiesto_pdf.py`

**Interfaces:**
- Consumes: `comparar(manifiesto, salida, anteriores)`, `programacion_manual.editar(datos, salida_id, usuario)`.
- Produces: decisión `viaje_<campo>` con valores `anterior|pdf`; rechazo de ausencia, manipulación o cambio posterior de PDF/salida.

- [ ] Añadir pruebas que fallen para cambio parcial aprobado, rechazo de viaje importado/iniciado, ficha ambigua y cambios simultáneos de pasajeros protegidos.
- [ ] Ejecutar los tests nuevos y comprobar el fallo esperado.
- [ ] Aplicar las elecciones en una sola transacción reutilizando `editar` y volver a comparar antes de guardar pasajeros.
- [ ] Ejecutar tests nuevos y existentes de manifiesto y programación; comprobar 0 fallos.

### Task 2: Vista de decisiones de cabecera

**Files:**
- Modify: `templates/movil/_manifiesto_pdf.html`
- Modify: `static/manifiesto_pdf.js`
- Test: `movil/test_manifiesto_pdf.py`

**Interfaces:**
- Consumes: diferencias de la previa y elegibilidad de edición del servidor.
- Produces: radios obligatorios para cada diferencia en viajes manuales editables; en otros viajes solo comparación y botón deshabilitado.

- [ ] Probar renderizado de opciones y bloqueo en los distintos tipos de viaje.
- [ ] Implementar el diseño aprobado, con valores seguros y accesibilidad de los controles; actualizar versión del JS si se usa caché.
- [ ] Verificar la previa real en navegador, incluidos cambio de archivo, pasajeros y errores de guardado.
- [ ] Ejecutar batería relevante, revisar diff y confirmar; publicar solo tras verificación.
