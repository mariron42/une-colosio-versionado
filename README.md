# Colosio–Solidaridad · memoria de recorridos

Piloto académico de Ingeniería de Datos, Hermosillo. Permite elegir dos meses y comparar los fragmentos observados de la Línea 4 Centro en el cruce de Luis Donaldo Colosio y Solidaridad. El cierre comenzó el 2 de enero de 2025 y el paso a desnivel se inauguró el 25 de enero de 2026. [Anuncio municipal](https://www.hermosillo.gob.mx/noticias2018/imprimir.aspx?a=17097&template=print-article.htm).

![Visor con el ejemplo sintético: dos fechas comparadas, corredor de 40 m, tramos que solo aparecen en una fecha y cronología de la obra](docs/visor-sintetico.png)

*Captura del ejemplo sintético: calles, fechas y posiciones inventadas.*

## Ejecutar un clon público

~~~sh
git clone https://github.com/mariron42/une-colosio-versionado.git
cd une-colosio-versionado
docker compose up --build -d
~~~

[Mapa local](http://localhost:8766) · [Presentación](http://localhost:8766/presentacion.html). Sin credenciales se carga el **ejemplo sintético**: una ruta y un cruce inventados, con 15 meses ficticios (dic 2000 – feb 2002), un cierre y una reapertura ficticios. El visor y la presentación lo rotulan como tal. Si conservaba el volumen de una versión anterior, el nuevo volumen `sintetico` empieza limpio.

## Ejecutar con los GPS autorizados

Se requiere una cuenta con acceso al [dataset privado](https://huggingface.co/datasets/Marcelinux/une-colosio-solidaridad) y la CLI de Hugging Face en el equipo. La autenticación y la descarga ocurren fuera del contenedor. La revisión fija el contenido utilizado en la entrega; el contrato de datos no cambió con el rediseño.

~~~sh
hf auth login
hf download Marcelinux/une-colosio-solidaridad --repo-type dataset --revision e9812c44698bc2c55662bfb8e289d24fcf036edc --local-dir datos-locales
docker compose -f compose.yaml -f compose.privado.yaml up --build -d
~~~

El segundo archivo de Compose monta los CSV en modo de solo lectura y usa el volumen `real`. Para tener las dos modalidades a la vez, levante la sintética como otro proyecto y en otro puerto: `UNE_PUERTO=8768 docker compose -p une-colosio-sintetico up --build -d`.

## Cómo leer el visor

- **Comparar dos fechas.** Los dos accesos directos abren los pares de la exposición: el cierre (15 dic 2024 → 15 ene 2025) y la inauguración (15 ene → 15 feb 2026). Los selectores A y B permiten cualquier otro par con A anterior a B. El par queda en la URL (`?a=20250315&b=20251015`).
- **Mapa.** Encuadre fijo para todas las fechas (botón *Cruce* para acercarse). A en azul con su corredor de 40 m; B en negro; en naranja lo que solo aparece en B; en morado discontinuo lo que solo aparece en A; puntos = posiciones GPS. La leyenda activa y oculta capas.
- **Panel.** Etapa de cada fecha, evento intermedio, metros fuera del corredor y la evidencia (pasadas, posiciones, cadencia, horario).
- **Segundo nivel.** *Linaje, huellas y bitácora* muestra IDs, padres, la huella SHA-256 de gold y cada corrida. `?panel=bitacora` lo abre directamente.
- Desde una diapositiva, *Abrir este par en el mapa* (o la tecla `M`) abre el par con un botón para volver a esa diapositiva.

## Guion de la demo (5 min)

La demo usa una base separada del visor principal y su propio mapa en `/demo/`.

~~~sh
docker compose exec rutas .venv/bin/python demo.py preparar   # todos los lotes menos el último
docker compose exec rutas .venv/bin/python demo.py nuevo      # llega el lote: versión nueva con padre
docker compose exec rutas .venv/bin/python demo.py repetir    # 0 posiciones leídas, misma huella gold
~~~

Después de `nuevo`, abrir [localhost:8766/demo/?panel=bitacora&volver=demo](http://localhost:8766/demo/?panel=bitacora&volver=demo): la corrida más reciente aparece como publicada. Tras `repetir`, la primera fila dice *omitido (ya publicado)*, 0 posiciones leídas y la misma huella que la anterior. El botón *Volver a la diapositiva* regresa a la presentación. `demo.py` sin argumentos hace la autoverificación en una carpeta temporal.

## Pruebas

~~~sh
docker compose exec rutas .venv/bin/python -m unittest -v   # pipeline, exportación, caso y demo
node --test test_visor.mjs                                  # navegación del visor (opcional, requiere Node)
~~~

## Qué representa un mes

Se tomó el día 15 de cada mes entre diciembre de 2024 y febrero de 2026. El extractor selecciona hasta dos pasadas de unidades distintas en un corredor de 1.3 km alrededor del cruce, de norte a sur. Entre las candidatas escoge trazos con menor distancia de Hausdorff mediana frente a las otras pasadas válidas de ese día. El alias de unidad se reinicia en cada lote. Se conserva el instante UTC. Los 15 lotes incluyen 343 posiciones en 30 pasadas.

Cada versión candidata une posiciones consecutivas y conserva vínculos al lote y a sus fragmentos. El mapa muestra la calle de referencia, el cruce, ambas versiones y el tramo que queda fuera de un corredor de 40 metros alrededor de la otra geometría. El muestreo es más espaciado en algunos meses. Una diferencia puede responder a cobertura o interpolación. Para atribuir un desvío a la obra harían falta más días, sentidos y evidencia independiente. La capa vial de contexto procede del 15 de diciembre de 2024. [OpenStreetMap, atribución y licencia](https://www.openstreetmap.org/copyright).

## Flujo reproducible

| Etapa | Grano y producto |
|---|---|
| Bronze | Una fila original por lote y ordinal. Checkpoint con huella de contenido y configuración. |
| Silver | Catálogo de rutas, posición única por ruta/unidad/instante, rechazo con motivo y fragmento continuo por unidad. |
| Gold | Versión inmutable por ruta y lote con padre, método y evidencia. Comparación consecutiva y registro de revisiones. |
| Visor | `mapa.json` con gold, pasadas, etapas y atajos del caso (`caso.py`), más cartografía de fondo. Calcula además comparaciones entre meses no consecutivos al exportar. Descarga GeoJSON de las versiones y las diferencias consecutivas. `mapa.js` dibuja el mapa en el visor y en la presentación, sin servicios externos. |
| Operación | Una transacción por lote. Diez consultas de calidad, registros por etapa, rollback y reintento. |

Cada archivo en `sql/` contiene la definición y la carga de una tabla. Cada corrida registra en la bitácora la huella SHA-256 de gold al cerrar o al omitir un lote ya publicado. El rechazo de una fila conserva su contenido en bronze; un error fatal revierte el lote. Los cambios de catálogo y lotes tardíos se reconstruyen en una edición separada.

El repositorio público contiene software, generador sintético y pruebas. Los archivos GPS, los productos geográficos y la base de ejecución quedan fuera de Git y del contexto de construcción de Docker. Los scripts opcionales de preparación del dataset utilizan pandas, PyArrow y Shapely sobre el inventario privado de la tesis.
