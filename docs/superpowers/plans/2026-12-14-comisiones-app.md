# Comisiones en la app Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Mostrar comisiones con detalle en Inicio y avisarlas dentro de la app.

**Architecture:** El panel Django guarda la comisión y un Aviso en la misma transacción. `inicio` expone comisiones propias actuales y próximas; Flutter las presenta.

**Tech Stack:** Django, PostgreSQL, Flutter.

**Spec:** `docs/superpowers/specs/2026-12-14-comisiones-app-design.md`

## Global Constraints
- Sin Firebase ni notificaciones Android durante pruebas locales; no instalar APK ni activar cuentas reales sin aprobación adicional.
- Motivo, período y trabajador solo dentro de la app; notificación del sistema sin esos datos.
- No modificar la lógica actual de marcación y GPS ni las comisiones ya registradas.

## Review Focus
- Un trabajador ajeno no ve la comisión ni recibe avisos de otro perfil: probar filtro de snapshot y token vinculado al perfil autenticado.
- Comisión futura no exime GPS antes de `desde`: probar `comision_actual` conservado.
- Fallo de FCM no revierte autorización: probar envío fuera de transacción.
- Reintento de alta de token no duplica notificaciones: probar actualización idempotente.
- Intervalos vencidos no saturan Inicio: probar exclusión de comisiones pasadas.

---

### Task 1: Datos y avisos internos de comisiones

**Files:** `movil/panel.py`, `movil/views.py`, `movil/test_panel_operativo.py`.

**Interfaces:** `inicio` entrega `comisiones: [{id, desde, hasta, motivo}]` del perfil autenticado con `hasta >= now`, ordenadas por `desde`; `comision_actual` permanece booleano.

- [x] Añadir pruebas de autorización que creen un `Aviso` para el perfil y pruebas de snapshot que incluyan solo comisiones propias actuales/futuras sin alterar la exención GPS.
- [x] Ejecutar pruebas dirigidas y comprobar el fallo previo al cambio.
- [x] Guardar aviso al autorizar y devolver comisiones en snapshot.
- [x] Ejecutar pruebas dirigidas y comprobar que pasan.

### Task 2: Tarjetas en Inicio

**Files:** `mobile/lib/main.dart`, pruebas Flutter si el SDK está disponible.

**Interfaces:** Consume `comisiones` del Task 1; `comision_actual` sigue guiando la marcación.

- [x] Probar las tarjetas de comisiones actuales y próximas y ausencia de textos eliminados en CUMBE (4); comisiones futuras cubiertas por prueba de API.
- [x] Implementar presentación responsiva con fecha/hora, estado y motivo; mantener botones de marcación intactos.
- [x] Analizar Flutter (sin errores nuevos; advertencias anteriores) y verificar pantalla en CUMBE (4) tras instalación `adb install -r`, conservando datos.
