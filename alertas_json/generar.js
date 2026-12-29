#!/usr/bin/env node
/* Genera alertas.json: abre index.html en un navegador sin ventana, espera la
   revisión de alertas del visor y guarda el resultado. Así el archivo usa las
   mismas reglas que la página y no hay que mantenerlas en dos partes.

   Uso: node alertas_json/generar.js salida.json
   Variables opcionales:
     SOFAR_TOKEN   incluye las alertas de las boyas Sofar
     CHROME_PATH   ruta del navegador (por defecto, el Chrome instalado) */
const fs = require('fs'), path = require('path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');

const SITIO = 'https://danarvaez.github.io/COPAS_LOFEC_dashboard/';
const APIS = ['https://api.lofec.oceanografia.udec.cl/', 'https://api.sofarocean.com/'];
const INTENTOS = 3, CADA_MIN = 60;
const token = process.env.SOFAR_TOKEN || '';

async function revisar(navegador) {
  const ctx = await navegador.newContext({ locale: 'es-CL', timezoneId: 'America/Santiago' });
  try {
    const pag = await ctx.newPage();
    const html = fs.readFileSync(path.join(__dirname, '..', 'index.html'), 'utf8');
    // la página local se sirve con la dirección del sitio, para que las API la acepten (CORS)
    await pag.route(new URL(SITIO).origin + '/**', r => r.abort()); // nada más se pide al sitio (p. ej. el favicon)
    await pag.route(SITIO, r => r.fulfill({ contentType: 'text/html; charset=utf-8', body: html }));
    await pag.addInitScript(sofar => localStorage.setItem('lofec-cfg2',
      JSON.stringify({ user: 'lofec', p_cod: '1234', stations: ['ST18', 'BYDCHT'], sofar })), token);
    // las funciones del visor omiten los sensores que no pudieron consultar: aquí se cuentan
    let fallidas = 0;
    const esApi = u => APIS.some(a => u.startsWith(a));
    pag.on('requestfailed', r => { if (esApi(r.url())) fallidas++; });
    pag.on('response', r => { if (esApi(r.url()) && !r.ok()) fallidas++; });
    await pag.goto(SITIO, { waitUntil: 'domcontentloaded' });
    await pag.waitForFunction(() => window.LOFEC_ALERTAS, null, { timeout: 240000, polling: 500 });
    return { ...(await pag.evaluate(() => window.LOFEC_ALERTAS)), fallidas };
  } finally { await ctx.close(); }
}

const completa = r => r && r.live && r.sofar !== 'error' && !r.fallidas;
const puntaje = r => (!r ? -1 : (r.live ? 1e6 : 0) + (r.sofar === 'error' ? 0 : 1e5) - r.fallidas);

function documento(r) {
  const lofec = !!(r && r.live), ahora = new Date();
  // sin la API LOFEC el visor muestra datos guardados: sus alertas no se publican
  const alertas = !lofec ? null : r.alertas.filter(a => a.estacion !== 'Sofar' || r.sofar === 'ok');
  const n = s => alertas && alertas.filter(a => a.severidad === s).length;
  return {
    version: 1,
    descripcion: 'Alertas activas de las estaciones LOFEC (Universidad de Concepción). Horas en UTC; las de «mensaje», en hora de Chile.',
    sitio: SITIO,
    actualizado: ahora.toISOString(),
    proxima_actualizacion: new Date(+ahora + CADA_MIN * 60e3).toISOString(),
    estado: !lofec ? 'error' : completa(r) ? 'ok' : 'parcial',
    fuentes: { lofec: lofec ? 'ok' : 'error', sofar: r ? r.sofar : token ? 'error' : 'sin_token' },
    consultas_fallidas: r ? r.fallidas : null,
    resumen: { total: alertas && alertas.length, criticas: n('critica'), advertencias: n('advertencia'), sensores_revisados: lofec ? r.sensores : null },
    alertas,
  };
}

(async () => {
  const salida = process.argv[2];
  if (!salida) { console.error('Falta el archivo de salida'); process.exit(2); }
  const navegador = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : { channel: 'chrome' });
  let mejor = null;
  try {
    for (let i = 1; i <= INTENTOS && !completa(mejor); i++) {
      if (i > 1) await new Promise(ok => setTimeout(ok, 20000));
      let r = null;
      try { r = await revisar(navegador); } catch (e) { console.log(`Intento ${i}: ${e.name}`); }
      if (r) console.log(`Intento ${i}: LOFEC ${r.live ? 'ok' : 'sin conexión'}, Sofar ${r.sofar}, ${r.fallidas} consultas fallidas`);
      if (puntaje(r) > puntaje(mejor)) mejor = r;
    }
  } finally { await navegador.close(); }
  const doc = documento(mejor), texto = JSON.stringify(doc, null, 1) + '\n';
  if (token && texto.includes(token)) throw new Error('La salida contiene el token de Sofar: no se guarda');
  fs.writeFileSync(salida, texto);
  console.log(`${doc.estado}: ${doc.resumen.total ?? 'sin'} alertas`);
})().catch(e => { console.error(e.message); process.exit(1); });
