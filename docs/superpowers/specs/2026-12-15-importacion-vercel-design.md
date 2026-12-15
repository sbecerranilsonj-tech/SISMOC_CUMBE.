# Importación de asistencia compatible con Vercel

## Objetivo
Conservar la carga atómica de Excel de asistencia y su resultado sin confiar en hilos de servidor en Vercel. Mantener la experiencia actual de progreso en el despliegue local.

## Diseño aprobado
En Vercel, procesar dentro de la petición HTTP y responder JSON al terminar. Mostrar espera indeterminada, nunca un porcentaje inventado. En local, mantener streaming NDJSON y progreso real. Un fallo revierte la transacción; no migrar datos reales ni desplegar.

## Alternativas
- Worker externo: permite progreso real pero agrega servicios y costo; descartado para la primera versión gratuita.
- Hilo daemon actual: funciona localmente, pero no ofrece garantías en Functions; se conserva solo fuera de Vercel.

## Límite
Los archivos que superen los límites de tiempo o tamaño de Vercel necesitarán otro flujo. Supabase, huellero y despliegue son etapas separadas.
