document.addEventListener('DOMContentLoaded', () => {
  const form = document.querySelector('[data-manifiesto-form]');
  if (!form) return;
  const dialog = document.querySelector('[data-manifiesto-dialog]');
  const archivo = form.querySelector('[data-manifiesto-archivo]');
  const previa = form.querySelector('[data-manifiesto-previa]');
  const cargando = form.querySelector('[data-manifiesto-cargando]');
  const estado = form.querySelector('[data-manifiesto-estado]');
  const estadoCaja = form.querySelector('[data-manifiesto-estado-caja]');
  const nombre = form.querySelector('[data-manifiesto-nombre]');
  const ocupados = form.querySelector('[data-manifiesto-ocupados]');
  const capacidadEl = form.querySelector('[data-manifiesto-capacidad]');
  const resumen = form.querySelector('[data-manifiesto-resumen]');
  const vacios = form.querySelector('[data-manifiesto-vacios]');
  const pisos = form.querySelector('[data-manifiesto-pisos]');
  const p1 = form.querySelector('[data-piso1]');
  const p2 = form.querySelector('[data-piso2]');
  const correcciones = form.querySelector('[data-manifiesto-correcciones]');
  const campos = form.querySelector('[data-manifiesto-campos]');
  const confirmar = form.querySelector('[data-manifiesto-confirmar]');
  const accion = form.querySelector('[name=accion]');
  const huella = form.querySelector('[data-manifiesto-huella]');
  const huellaCabecera = form.querySelector('[data-manifiesto-cabecera-huella]');
  const diferenciasViaje = form.querySelector('[data-manifiesto-diferencias-viaje]');
  const cambiosViaje = form.querySelector('[data-manifiesto-cambios-viaje]');
  const avisoViaje = form.querySelector('[data-manifiesto-aviso-viaje]');
  const revisionCaja = form.querySelector('[data-manifiesto-revision]');
  const revisionLista = form.querySelector('[data-manifiesto-revision-lista]');
  const lista = document.querySelector('[data-manifiesto-lista]');
  const totalLista = lista.querySelector('[data-manifiesto-lista-total]');
  const filas = lista.querySelector('[data-manifiesto-filas]');
  let capacidad = 0;
  let revision = 0;
  let control;

  const tono = valor => { estadoCaja.dataset.tono = valor; };
  const limpiar = () => {
    previa.hidden = true;
    cargando.hidden = true;
    correcciones.hidden = true;
    confirmar.disabled = true;
    form.removeAttribute('aria-busy');
    estadoCaja.hidden = false;
    nombre.textContent = 'Sin archivo seleccionado';
    estado.textContent = 'Selecciona un PDF para revisarlo.';
    ocupados.textContent = '—';
    capacidadEl.textContent = '—';
    resumen.textContent = '';
    vacios.textContent = '';
    accion.value = 'pasajeros_pdf';
    huella.value = '';
    huellaCabecera.value = '';
    diferenciasViaje.hidden = true;
    revisionCaja.hidden = true;
    cambiosViaje.replaceChildren();
    revisionLista.replaceChildren();
    filas.replaceChildren();
    if (lista.open) lista.close();
    tono('neutro');
  };
  function actualizarCorrecciones() {
    let visibles = 0;
    campos.querySelectorAll(':scope > label').forEach(etiqueta => {
      const asiento = etiqueta.dataset.asiento;
      const elegido = form.querySelector(`input[name="decision_${asiento}"]:checked`);
      const conservar = elegido?.value === 'anterior';
      etiqueta.hidden = conservar;
      const entrada = etiqueta.querySelector('input');
      if (entrada) { entrada.required = !conservar; entrada.disabled = conservar; }
      if (!conservar) visibles++;
    });
    correcciones.hidden = !visibles;
  }

  document.querySelector('[data-manifiesto-select]').addEventListener('click', () => {
    if (!dialog.open) dialog.showModal();
    archivo.click();
  });
  dialog.querySelector('[data-manifiesto-cambiar]').addEventListener('click', () => archivo.click());
  dialog.querySelector('[data-manifiesto-cerrar]').addEventListener('click', () => dialog.close());
  form.querySelector('[data-manifiesto-ver]').addEventListener('click', () => {
    if (!previa.hidden) lista.showModal();
  });
  lista.querySelector('[data-manifiesto-lista-cerrar]').addEventListener('click', () => lista.close());
  const par = (etiqueta, valor) => {
    const caja = document.createElement('div');
    const titulo = document.createElement('small');
    titulo.textContent = etiqueta;
    const dato = document.createElement('strong');
    dato.textContent = valor || '—';
    caja.append(titulo, dato);
    return caja;
  };
  const compararPasajeros = (fila) => {
    const caja = document.createElement('div');
    caja.className = 'bus-manifiesto-revision-fila';
    const titulo = document.createElement('h4');
    titulo.textContent = `Asiento ${fila.asiento}`;
    const valores = document.createElement('div');
    valores.className = 'bus-manifiesto-revision-valores';
    const texto = p => p
      ? `${p.nombre} · ${p.documento} · ${p.referencia}${p.edad ? ` · ${p.edad} años` : ''}${p.nota ? ` · ${p.nota}` : p.punto && p.punto !== p.origen ? ` · Sube: ${p.punto}` : ''}`
      : 'No aparece';
    valores.append(par('REGISTRADO ANTES', texto(fila.anterior)), par('NUEVO PDF', texto(fila.nuevo)));
    const opciones = document.createElement('div');
    opciones.className = 'bus-manifiesto-revision-opciones';
    const manual = document.createElement('div');
    manual.className = 'bus-manifiesto-revision-manual';
    const base = fila.nuevo || fila.anterior;
    ['referencia', 'nombre', 'documento'].forEach(campo => {
      const etiqueta = document.createElement('label');
      etiqueta.textContent = campo[0].toUpperCase() + campo.slice(1);
      const input = document.createElement('input');
      input.name = `manual_${campo}_${fila.asiento}`;
      input.maxLength = campo === 'nombre' ? 180 : campo === 'documento' ? 25 : 100;
      input.value = base?.[campo] || '';
      etiqueta.append(input);
      manual.append(etiqueta);
    });
    manual.hidden = true;
    const elegir = (valor, textoOpcion, permitido) => {
      if (!permitido) return;
      const etiqueta = document.createElement('label');
      const radio = document.createElement('input');
      radio.type = 'radio';
      radio.name = `decision_${fila.asiento}`;
      radio.value = valor;
      radio.required = true;
      radio.addEventListener('change', () => {
        manual.hidden = valor !== 'manual';
        manual.querySelectorAll('input').forEach(input => { input.required = !manual.hidden; });
        actualizarCorrecciones();
      });
      etiqueta.append(radio, document.createTextNode(textoOpcion));
      opciones.append(etiqueta);
    };
    elegir('anterior', 'Conservar anterior', !!fila.anterior);
    elegir('pdf', 'Usar PDF nuevo', !!fila.nuevo && fila.anterior?.estado !== 'EMBARCADO' && fila.anterior?.estado !== 'DESEMBARCADO');
    elegir('manual', 'Corregir manualmente', fila.anterior?.estado !== 'EMBARCADO' && fila.anterior?.estado !== 'DESEMBARCADO');
    elegir('descartar', 'Descartar', fila.anterior?.estado !== 'EMBARCADO' && fila.anterior?.estado !== 'DESEMBARCADO');
    caja.append(titulo, valores, opciones, manual);
    return caja;
  };
  dialog.addEventListener('close', () => {
    if (lista.open) lista.close();
    revision++;
    control?.abort();
    archivo.value = '';
    limpiar();
  });
  archivo.addEventListener('change', async () => {
    revision++;
    control?.abort();
    limpiar();
    if (!archivo.files.length) return;
    const actual = revision;
    nombre.textContent = archivo.files[0].name;
    if (!dialog.open) dialog.showModal();
    estadoCaja.hidden = true;
    tono('leyendo');
    cargando.hidden = false;
    form.setAttribute('aria-busy', 'true');
    control = new AbortController();
    const datos = new FormData(form);
    datos.set('accion', 'pasajeros_pdf_previa');
    try {
      const respuesta = await fetch(form.action || location.href, {
        method: 'POST', body: datos, credentials: 'same-origin', signal: control.signal,
      });
      const resultado = await respuesta.json();
      if (actual !== revision) return;
      if (!respuesta.ok) throw new Error(resultado.error || 'No se pudo leer el manifiesto.');
      capacidad = resultado.capacidad;
      ocupados.textContent = resultado.ocupados;
      capacidadEl.textContent = capacidad;
      resumen.textContent = resultado.diferencias_viaje?.length
        ? 'Hay datos del viaje que no coinciden con el PDF.'
        : 'Viaje, placa y conductores coinciden.';
      resumen.dataset.coincide = resultado.diferencias_viaje?.length ? 'false' : 'true';
      vacios.textContent = `Asientos libres: ${resultado.vacios.join(', ') || 'ninguno'}.`;
      huella.value = resultado.huella_anteriores;
      huellaCabecera.value = resultado.huella_cabecera;
      const editable = resultado.cabecera_editable && !(resultado.diferencias_viaje || [])
        .some(cambio => cambio.campo === 'capacidad');
      avisoViaje.textContent = editable
        ? 'Elige qué conservar en cada diferencia. Solo se aplicarán cambios a un viaje manual no iniciado, tras validar su programación.'
        : 'Esta programación no admite cambios desde el PDF. Usa Editar viaje o selecciona un manifiesto que coincida; la capacidad debe concordar con el bus.';
      (resultado.diferencias_viaje || []).forEach(cambio => {
        const fila = document.createElement('div');
        const titulo = document.createElement('h4');
        titulo.textContent = cambio.campo[0].toUpperCase() + cambio.campo.slice(1);
        const valores = document.createElement('div');
        valores.className = 'bus-manifiesto-revision-valores';
        valores.append(par('REGISTRADO ANTES', cambio.anterior), par('NUEVO PDF', cambio.nuevo));
        fila.append(titulo, valores);
        if (editable) {
          const opciones = document.createElement('div');
          opciones.className = 'bus-manifiesto-revision-opciones';
          [['anterior', 'Conservar registrado'], ['pdf', 'Usar dato del PDF']].forEach(([valor, texto]) => {
            const etiqueta = document.createElement('label');
            const radio = document.createElement('input');
            radio.type = 'radio';
            radio.name = `viaje_${cambio.campo}`;
            radio.value = valor;
            radio.required = true;
            etiqueta.append(radio, document.createTextNode(texto));
            opciones.append(etiqueta);
          });
          fila.append(opciones);
        }
        cambiosViaje.append(fila);
      });
      diferenciasViaje.hidden = !cambiosViaje.children.length;
      if (resultado.anteriores_count || (resultado.diferencias_viaje?.length && editable)) {
        accion.value = 'pasajeros_pdf_revision';
        resultado.comparacion.filter(fila => fila.anterior)
          .forEach(fila => revisionLista.append(compararPasajeros(fila)));
        revisionCaja.hidden = !revisionLista.children.length;
      }
      pisos.hidden = form.dataset.confirmada === 'true';
      p1.required = !pisos.hidden;
      p2.required = !pisos.hidden;
      totalLista.textContent = `${resultado.ocupados} pasajeros · ${archivo.files[0].name}`;
      filas.replaceChildren();
      campos.replaceChildren();
      resultado.pasajeros.forEach(p => {
        const tr = document.createElement('tr');
        [p.asiento, p.nombre, p.documento, p.referencia, p.nota || '—'].forEach(valor => {
          const td = document.createElement('td');
          td.textContent = valor;
          tr.append(td);
        });
        filas.append(tr);
        if (resultado.advertencias.includes(p.asiento)) {
          const label = document.createElement('label');
          label.dataset.asiento = p.asiento;
          label.textContent = `Asiento ${p.asiento}: corrige la observación ilegible`;
          const input = document.createElement('input');
          input.name = `correccion_${p.asiento}`;
          input.maxLength = 150;
          input.required = true;
          input.placeholder = 'Ej.: sube en cruce de Zaña';
          label.append(input);
          campos.append(label);
        }
      });
      actualizarCorrecciones();
      // Las etiquetas recién creadas por fila conservan su visibilidad si ya
      // había una decisión marcada para ese asiento.
      correcciones.hidden = ![...campos.children].some(etiqueta => !etiqueta.hidden);
      cargando.hidden = true;
      form.removeAttribute('aria-busy');
      estadoCaja.hidden = false;
      previa.hidden = false;
      confirmar.disabled = !diferenciasViaje.hidden && !editable;
      estado.textContent = confirmar.disabled
        ? 'Corrige primero la programación del viaje y vuelve a subir el PDF.'
        : revisionCaja.hidden
          ? (campos.children.length ? `Requiere ${campos.children.length} correcciones.` : 'Revisa el resumen y confirma cuando estés listo.')
          : `Revisa ${revisionLista.children.length} diferencias antes de confirmar.`;
      tono(!diferenciasViaje.hidden || !revisionCaja.hidden || campos.children.length ? 'aviso' : 'ok');
    } catch (error) {
      if (actual !== revision) return;
      cargando.hidden = true;
      form.removeAttribute('aria-busy');
      estadoCaja.hidden = false;
      const motivo = error instanceof TypeError || error instanceof SyntaxError
        ? 'No se pudo completar la lectura del PDF. Vuelve a intentarlo; si continúa, cambia el archivo.'
        : (error.message || 'No se pudo revisar el PDF. Prueba de nuevo o cambia el archivo.');
      estado.textContent = `No pudimos revisar este PDF. Motivo: ${motivo}`;
      tono('error');
    }
  });
  form.addEventListener('submit', event => {
    if (previa.hidden || (!pisos.hidden && Number(p1.value) + Number(p2.value) !== capacidad)) {
      event.preventDefault();
      estado.textContent = previa.hidden
        ? 'Selecciona un PDF válido antes de guardar.'
        : `Los asientos de ambos pisos deben sumar ${capacidad}.`;
      tono('error');
      if (!pisos.hidden) p1.focus();
      return;
    }
    confirmar.disabled = true;
  });
});
