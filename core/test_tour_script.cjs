// Ejecutar: node core/test_tour_script.cjs [ruta-del-parcial]
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const file = process.argv[2] || path.join(__dirname, '../templates/_tour_guiado.html');
const html = fs.readFileSync(file, 'utf8');
const script = html.match(/<script>([\s\S]*?)<\/script>/)[1]
  .replace(/{%[\s\S]*?%}/g, '')
  .replace(/{{[\s\S]*?}}/g, 'usuario_prueba');
new vm.Script(script); // Detecta comillas rotas aunque las pruebas de Django pasen.
const definitions = script.slice(script.indexOf('var TOURS ='), script.indexOf('var GRUPOS'));
const additions = script.slice(script.indexOf('TOURS.huellero.pasos ='), script.indexOf('var documentosTour'));
const context = vm.createContext({});
vm.runInContext(definitions + additions, context);
for (const module of ['huellero', 'asistencia', 'personal', 'excel-zk', 'conductores-control']) {
  assert.ok(context.TOURS[module].pasos.length > 10, module);
  for (const step of context.TOURS[module].pasos) {
    assert.ok(step.t && step.d, 'Cada paso necesita título y descripción');
    if (step.vista) assert.ok(context.vistasTour[step.vista], step.vista);
  }
}
assert.ok(context.TOURS.huellero.pasos.some(p => p.vista === 'manual' && p.q === '#tipoSelect'));
assert.ok(context.TOURS.asistencia.pasos.some(p => p.vista === 'jornada'));
assert.ok(context.TOURS.personal.pasos.some(p => p.vista === 'especiales'));
for (const clave of ['buses-embarque', 'ventas-embarque']) {
  assert.ok(context.TOURS[clave].pasos.length >= 5, `${clave}: recorrido propio de boletería`);
  assert.ok(context.TOURS[clave].pasos.every(p => p.q && p.t && p.d), `${clave}: pasos sobre controles reales`);
}
const routeStart = script.indexOf('function ubicacionActual()');
const routeEnd = script.indexOf('function claveDeVista()', routeStart);
const route = script.slice(routeStart, routeEnd);
assert.ok(route.indexOf("'/movil/buses'") < route.indexOf("'/movil')"), 'Buses antes del panel general');
assert.ok(route.indexOf("'/movil/ventas'") < route.indexOf("'/movil')"), 'Ventas antes del panel general');
assert.ok(route.includes("return 'buses-embarque'") && route.includes("return 'ventas-embarque'"));
for (const [pathname, expected] of [
  ['/movil/buses/', 'buses-embarque'],
  ['/movil/ventas/', 'ventas-embarque'],
  ['/movil/', 'movil'],
]) {
  const routeContext = vm.createContext({
    window: {location: {pathname}},
    document: {body: {classList: {contains: () => false}}},
  });
  vm.runInContext(route + 'resultado = ubicacionActual();', routeContext);
  assert.equal(routeContext.resultado, expected, pathname);
}
assert.ok(script.includes("iniciar(claveDeVista());"), 'Conservar inicio contextual');
assert.ok(!script.includes("encabezado.appendChild(boton)"), 'Sin iconos junto a títulos');
assert.ok(context.vistasTour.equipo.local.includes('modalConfigHuelleroLocal'),
  'La configuración de escritorio tiene un ID distinto de la web');
assert.equal(context.vistasTour.bus.parametro, 'salida');
assert.equal(context.vistasTour.bus.raiz, '[data-bus-dialog]');
assert.equal(context.TOURS['buses-embarque'].pasos.filter(p => p.vista === 'bus').length, 6);
assert.ok(script.includes('url.searchParams.set(def.parametro, enlace.value)'),
  'El viaje se consulta con GET y nunca se abre mediante POST');
assert.ok(script.includes('original.cloneNode(true)'), 'Conservar la estructura original de las ventanas');
assert.ok(!script.includes("el.open = true"), 'No expandir todos los desplegables durante la guía');
assert.ok(!script.includes('width:min(1000px,94vw)'), 'No imponer un tamaño genérico a todas las ventanas');
console.log('OK: sintaxis, cinco módulos, ventanas registradas e inicio contextual.');
