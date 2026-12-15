# Carga PDF de pasajeros Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Cargar y revisar automáticamente el PDF desde Subir pasajeros, corrigiendo dentro de un diálogo antes de guardar.

**Architecture:** Conservar el endpoint de vista previa y la confirmación existentes. Mover el formulario PDF a un diálogo independiente del diálogo de bus; reutilizar el selector Excel con etiqueta propia. El JS abre el selector PDF, presenta errores y correcciones y no habilita envío hasta recibir una vista previa válida.

**Tech Stack:** Django templates, JavaScript, CSS, Django tests.

**Spec:** `docs/superpowers/specs/2026-12-14-carga-pdf-dialogo-design.md`

## Global Constraints

- No guardar ni cambiar pasajeros en la vista previa.
- Conservar el importador Excel, CSRF, permisos y controles existentes.
- No tocar los cambios sin confirmar de otras funcionalidades.

## Review Focus

- PDF inválido: mostrar error y bloquear confirmación.
- Dos selecciones rápidas: la respuesta vieja no debe reemplazar la nueva.
- Cerrar diálogo durante una revisión: no guardar ni dejar un envío pendiente.
- Distribución sin confirmar: exigir que ambos pisos sumen la capacidad.
- Vista previa válida seguida de cambio de archivo: invalidar vista previa anterior.

---

### Task 1: Entrada principal y diálogo

**Files:** `templates/movil/buses.html`, `templates/movil/_manifiesto_pdf.html`, `static/buses_embarque.js`, `static/buses_embarque.css`, `static/manifiesto_pdf.js`

**Interfaces:** `[data-manifiesto-select]` abre `[data-manifiesto-archivo]`; el formulario de vista previa envía `pasajeros_pdf_previa`, y el de confirmación envía `pasajeros_pdf`.

- [x] Probar que el HTML muestra `Subir pasajeros` como selector PDF y `Subir Excel` independiente.
- [ ] Confirmar que la prueba falla con el estado actual (no ejecutado antes de modificar el HTML).
- [x] Crear diálogo compacto de vista previa fuera de `data-bus-dialog`, listado plegable y errores accesibles.
- [x] En `change` del archivo lanzar revisión automática, descartar respuestas obsoletas y bloquear envío salvo vista previa válida; conservar validaciones de pisos y correcciones.
- [ ] Ejecutar pruebas de plantilla y validación JS; comprobar apertura y errores visualmente si se dispone de sesión web.

### Task 2: Verificación de la confirmación

**Files:** `movil/test_manifiesto_pdf.py` (o prueba existente equivalente), `movil/buses.py` solo si un caso no está cubierto.

**Interfaces:** El endpoint mantiene `pasajeros_pdf_previa` sin efectos y `pasajeros_pdf` con revalidación transaccional.

- [x] Agregar prueba de vista previa sin distribución previa y sin escritura (ya existía en `test_previa_no_escribe_y_compara_viaje`).
- [ ] Comprobar fallo de la prueba antes de cualquier ajuste de backend necesario (no se modificó backend; comportamiento ya cubierto).
- [x] Comprobar que la confirmación rechaza discrepancias y no guarda parcialmente; mantener la lógica existente si ya cumple.
- [ ] Ejecutar pruebas dirigidas y verificación de Django.
