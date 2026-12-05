document.addEventListener('DOMContentLoaded', () => {
  const form = document.querySelector('[data-manifiesto-form]');
  if (!form) return;
  const archivo = form.querySelector('[data-manifiesto-archivo]');
  const previa = form.querySelector('[data-manifiesto-previa]');
  const estado = form.querySelector('[data-manifiesto-estado]');
  const boton = form.querySelector('[data-manifiesto-revisar]');
  const pisos = form.querySelector('[data-manifiesto-pisos]');
  const p1 = form.querySelector('[data-piso1]');
  const p2 = form.querySelector('[data-piso2]');
  let capacidad = 0;
  archivo.addEventListener('change', () => {
    previa.hidden = true;
    estado.textContent = 'Revisa de nuevo el PDF antes de guardar.';
  });
  boton.addEventListener('click', async () => {
    if (!archivo.files.length) { archivo.reportValidity(); return; }
    previa.hidden = true;
    estado.textContent = 'Comparando viaje y leyendo pasajeros…';
    boton.disabled = true;
    const datos = new FormData(form);
    datos.set('accion', 'pasajeros_pdf_previa');
    try {
      const respuesta = await fetch(form.action || location.href, {
        method: 'POST', body: datos, credentials: 'same-origin',
      });
      const resultado = await respuesta.json();
      if (!respuesta.ok) throw new Error(resultado.error || 'No se pudo leer el manifiesto.');
      capacidad = resultado.capacidad;
      form.querySelector('[data-manifiesto-resumen]').textContent =
        `${resultado.ocupados} pasajeros de ${capacidad} asientos. Viaje, placa y conductores coinciden.`;
      form.querySelector('[data-manifiesto-vacios]').textContent =
        `Asientos sin venta: ${resultado.vacios.join(', ') || 'ninguno'}.`;
      pisos.hidden = form.dataset.confirmada === 'true';
      p1.required = !pisos.hidden;
      p2.required = !pisos.hidden;
      const filas = form.querySelector('[data-manifiesto-filas]');
      filas.replaceChildren();
      resultado.pasajeros.forEach(p => {
        const tr = document.createElement('tr');
        [p.asiento, p.nombre, p.documento, p.referencia].forEach(valor => {
          const td = document.createElement('td');
          td.textContent = valor;
          tr.append(td);
        });
        const td = document.createElement('td');
        if (resultado.advertencias.includes(p.asiento)) {
          const label = document.createElement('label');
          label.textContent = `Corrige la observación ilegible del asiento ${p.asiento}: `;
          const input = document.createElement('input');
          input.name = `correccion_${p.asiento}`;
          input.maxLength = 150;
          input.required = true;
          input.placeholder = 'Ej.: sube en cruce de Zaña';
          label.append(input);
          td.append(label);
        } else {
          td.textContent = p.nota || '—';
        }
        tr.append(td);
        filas.append(tr);
      });
      previa.hidden = false;
      estado.textContent = resultado.advertencias.length
        ? 'Revisa y corrige las observaciones ilegibles antes de confirmar.'
        : 'Revisa los datos y confirma la distribución antes de guardar.';
    } catch (error) {
      estado.textContent = error.message || 'No se pudo revisar el PDF. Inténtalo de nuevo.';
    } finally {
      boton.disabled = false;
    }
  });
  form.addEventListener('submit', event => {
    if (previa.hidden || (!pisos.hidden && Number(p1.value) + Number(p2.value) !== capacidad)) {
      event.preventDefault();
      estado.textContent = previa.hidden
        ? 'Revisa primero el PDF antes de confirmar.'
        : `Los asientos de ambos pisos deben sumar ${capacidad}.`;
    }
  });
});
