# Estaciones LOFEC

Visor de datos oceanográficos y meteorológicos en vivo de las estaciones de LOFEC, Departamento de Oceanografía, Universidad de Concepción, y de las boyas de olas Sofar Spotter.

Creado por Diego Narváez (dnarvaez@oceanografia.udec.cl).

## Qué incluye

- **Estaciones ST18 y BYDCHT**: equipos, sensores, últimas lecturas y gráficos de 6 h a 30 días o por fechas.
- **Boxplots mensuales** de cada sensor, con hasta 12 meses de historial.
- **Comparación** de hasta 4 series, de cualquier estación o boya: superpuestas o apiladas, boxplot mensual comparado, dispersión con correlación y tabla resumen.
- **Rosas de viento mensuales** en m/s.
- **Posición de la boya ST18**: recorrido respecto al punto de fondeo, con alerta si sale del radio permitido.
- **Boyas Sofar Spotter**, en su propia pestaña: altura de ola, períodos, dirección, temperatura superficial, viento y presión.
- **Estado de sensores y alertas** en la página, que se revisan cada 10 minutos mientras está abierta, y **vigilante por WhatsApp o Telegram** con GitHub Actions (ver más abajo):
  - fallas de sensores: sin transmisión, lecturas inválidas, fuera de rango, saltos, valores repetidos;
  - coherencia de los datos;
  - condiciones meteorológicas: viento, ráfagas, caída de presión, MP2,5 y MP10, helada o calor;
  - oleaje alto y deriva de las boyas.

  Si se activan, también llegan avisos del navegador.

## Fuentes de datos

- API LOFEC: `https://api.lofec.oceanografia.udec.cl`
- API Sofar: `https://api.sofarocean.com`

La página consulta las dos APIs directamente desde el navegador. Si la API LOFEC no responde, muestra una muestra guardada el 4 de diciembre de 2026.

## Credenciales

- **Token de Sofar:** no está en el código. Al abrir la pestaña «Boyas Sofar», la página lo pide una vez y lo guarda solo en el navegador de cada persona. También se puede cambiar en «Conexión a la API», al pie de cada estación.
- **Clave de la API LOFEC:** va incluida en el código para que la página funcione sin configuración. Como el repositorio es público, cualquiera puede verla. Se puede cambiar en «Conexión a la API».

## Publicar con GitHub Pages

1. Sube `index.html`, `.nojekyll` y este `README.md` a la raíz del repositorio, en la rama `main`.
2. En el repositorio, entra a **Settings → Pages**.
3. En **Build and deployment**, elige **Deploy from a branch**, rama `main` y carpeta `/ (root)`, y guarda.
4. Después de uno o dos minutos, la página queda en `https://<usuario>.github.io/<repositorio>/`.

## Estructura

Todo está en un solo archivo, `index.html`: HTML, estilos, código, logos y la muestra de respaldo. No necesita compilación ni dependencias. Para modificarlo, basta con editar ese archivo.

Las preferencias de cada persona quedan guardadas en su propio navegador: pestaña activa, límites de alerta, referencia GPS y comparaciones.

## Alertas en JSON abierto

Las alertas del visor también se publican en un archivo JSON que cualquiera puede leer, sin clave y desde cualquier página web:

<https://raw.githubusercontent.com/danarvaez/COPAS_LOFEC_dashboard/datos/alertas.json>

```js
const r = await fetch('https://raw.githubusercontent.com/danarvaez/COPAS_LOFEC_dashboard/datos/alertas.json');
const { actualizado, estado, alertas } = await r.json();
```

El flujo **Alertas en JSON** (GitHub Actions) lo actualiza cada hora. Abre `index.html` en un navegador sin ventana, así que usa las mismas reglas de la página, con los umbrales por defecto.

| Campo | Contenido |
|---|---|
| `actualizado`, `proxima_actualizacion` | Hora de la revisión y de la siguiente, en UTC |
| `estado` | `ok`; `parcial`, si falló alguna consulta y pueden faltar alertas; `error`, si no respondió la API LOFEC |
| `fuentes` | Estado de cada API. `sofar` es `sin_token` si no se revisan las boyas |
| `resumen` | Número de alertas, por severidad, y de sensores revisados |
| `alertas` | Lista de alertas. Es `null`, no una lista vacía, cuando `estado` es `error` |

Cada alerta trae `id`, `estacion`, `equipo`, `equipo_nombre`, `sensor`, `sensor_nombre`, `severidad` (`critica` o `advertencia`), `tipo` (`sensor` para fallas, `condicion` para meteorología y oleaje), `mensaje` y `desde` (UTC, o `null`).

- **Atrasos:** GitHub puede iniciar tarde los flujos programados. Por eso cada ejecución sigue publicando cada hora durante 5 horas. Aun así puede haber vacíos: compara `actualizado` con la hora actual antes de usar los datos.
- **Boyas Sofar:** se incluyen solo si existe el secreto `SOFAR_TOKEN`. El token no se publica, pero las alertas de las boyas sí quedan públicas.
- **Rama `datos`:** guarda solo la última versión del archivo, para no llenar el historial de `main`.

## Vigilante de alertas críticas (WhatsApp / Telegram)

GitHub Actions revisa las APIs **cada 15 minutos**, aunque nadie tenga la página abierta. Si aparece una alerta crítica nueva o se resuelve una, envía un mensaje. Si nada cambia, no envía nada.

Qué revisa:

- **Estaciones LOFEC:**
  - un equipo sin datos hace más de 2 días;
  - un equipo o sensor sin transmisión;
  - todas las lecturas de las últimas 3 h inválidas;
  - el último valor fuera de rango.
- **Meteorología:** ráfaga de 17 m/s o más en la última hora, o una caída de presión de 5 hPa o más en 3 h.
- **GPS de la boya ST18:** las 2 últimas posiciones fuera del radio de 300 m, o sin transmisión por más de 1 h.
- **Boyas Sofar activas:**
  - sin transmisión por más de 2 h;
  - batería bajo 3,4 V;
  - Hs de 4,5 m o más;
  - posible deriva, a más de 500 m de su posición mediana de 3 días.
- **Las APIs:** si fallan en 2 revisiones seguidas.

La primera vez envía un resumen con las alertas críticas que estén activas en ese momento.

### Configuración

1. **Elige un canal:**
   - **WhatsApp (CallMeBot, gratis y solo para uso personal):** sigue los pasos de <https://www.callmebot.com/blog/free-api-whatsapp-messages/>. Agregas el número del bot a tus contactos, le envías «I allow callmebot to send me messages» y te responde con tu *apikey*.
   - **Telegram (gratis):** en Telegram, habla con **@BotFather**, crea un bot con `/newbot` y copia el token. Después envía cualquier mensaje a tu bot y abre `https://api.telegram.org/bot<TOKEN>/getUpdates` para ver tu `chat.id`.
2. **Agrega los datos como secretos** en el repositorio: **Settings → Secrets and variables → Actions → New repository secret**.

   | Secreto | Valor |
   |---|---|
   | `CALLMEBOT_PHONE` | Tu número con código de país, por ejemplo `+56912345678` |
   | `CALLMEBOT_APIKEY` | La clave que te envió CallMeBot |
   | `TELEGRAM_BOT_TOKEN` | El token de @BotFather (si usas Telegram) |
   | `TELEGRAM_CHAT_ID` | Tu chat id (si usas Telegram) |
   | `SOFAR_TOKEN` | El token de la API de Sofar (sin él, no revisa las boyas Sofar) |

3. **Prueba que funcione:** en **Actions → Vigilante de alertas → Run workflow**, marca «Enviar solo un mensaje de prueba» y ejecútalo. Te debería llegar un mensaje.
4. **Listo.** Desde ahí corre solo cada 15 minutos. El estado de las alertas se guarda en `vigilante/estado.json`, y solo se hace un commit cuando cambian las alertas.

### Ajustes

- **Umbrales, rangos, radio y referencia del GPS, estaciones y equipos excluidos:** `vigilante/config.json`.
- **Enlace al sitio en los mensajes:** escribe la dirección de tu página en `"sitio"` dentro de `config.json`.
- **Probar en tu computador sin enviar nada:** `python vigilante/vigilante.py --seco`.

### Notas

- GitHub puede retrasar las ejecuciones programadas algunos minutos en horas de alta demanda.
- En repositorios públicos, GitHub desactiva los flujos programados después de 60 días sin actividad en el repositorio. Si eso pasa, se reactivan desde la pestaña Actions.
