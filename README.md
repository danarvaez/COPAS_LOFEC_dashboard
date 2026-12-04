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
- **Estado de sensores y alertas**, que se revisan cada 10 minutos:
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
