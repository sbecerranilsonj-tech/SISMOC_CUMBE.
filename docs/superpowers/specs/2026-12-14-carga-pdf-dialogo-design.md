# Carga PDF de pasajeros desde el botón principal

`Subir pasajeros` es el único selector de archivo visible: selecciona directamente un PDF y ejecuta la vista previa al elegirlo. No mostrar «Manifiesto PDF · Elegir archivo», «Subir Excel» ni «Plantilla Excel» en esa pantalla. No se exige distribución previa para previsualizar: si falta, la confirmación solicita los asientos por piso y comprueba su suma contra la capacidad del manifiesto.

La revisión se abre en un diálogo compacto sobre el bus con resumen de ocupación, asientos libres, correcciones necesarias y un listado completo plegable. Errores de lectura o discordancia de fecha, ruta, placa, conductores o capacidad se comunican en el mismo diálogo, sin habilitar la confirmación. El documento no se guarda por previsualizarlo; solo `Confirmar y guardar pasajeros` envía el PDF y los datos corregidos al servidor. Conservar permisos, CSRF, revalidación, transacción, auditoría y protección de duplicados existentes.

No alterar los asientos ni los pasajeros registrados si el PDF no se confirma o falla la importación. No publicar viajes ni añadir notificaciones.
