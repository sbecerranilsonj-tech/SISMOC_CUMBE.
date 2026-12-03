const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

async function check(file) {
  const html = fs.readFileSync(file, 'utf8');
  assert.match(html, /id="dniSelect" data-buscador-inteligente="true"/);
  assert.match(html, /for="dniSelect"/);
  const modal = html.slice(html.indexOf('id="modalMarcacion"'));
  assert.match(modal.slice(0, modal.indexOf('</h4>')), /color: var\(--ds-ink/);
  const start = html.indexOf('async function confirmarMarcacion()');
  const end = html.indexOf('const vistaInicial', start);
  const script = html.slice(start, end).replace(/{%[\s\S]*?%}/g, '/marcar/').replace(/{{[\s\S]*?}}/g, 'test');
  let dni = '', requests = [], validity = '';
  const search = {setCustomValidity: value => { validity = value; }, reportValidity() {}, focus() {}};
  const context = vm.createContext({
    document: {getElementById: id => id === 'dniSelect-buscar' ? search : {value: id === 'dniSelect' ? dni : 'ENTRADA'}},
    fetch: async (url, options) => {
      requests.push(JSON.parse(options.body));
      return {ok: true, json: async () => ({})};
    },
    alert() {}, cerrarModal() {}, window: {location: {reload() {}}}
  });
  vm.runInContext(script, context);
  await context.confirmarMarcacion();
  assert.equal(requests.length, 0, 'Sin selección válida no se envía ninguna marca');
  assert.ok(validity.includes('sugerencias'));
  dni = '32323232';
  await context.confirmarMarcacion();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].dni, dni, 'Se conserva el DNI, no el texto del buscador');
  console.log('OK: título, buscador y validación de DNI en ' + file);
}

const root = path.resolve(__dirname, '..');
Promise.all([
  path.join(root, 'templates/index.html'),
  path.join(root, 'PROYECTOS/SISMOC_CUMBE_ESCRITORIO/frontend/templates/index.html')
].map(check)).catch(error => { console.error(error); process.exitCode = 1; });
