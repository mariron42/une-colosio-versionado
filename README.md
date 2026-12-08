# Colosio–Solidaridad · memoria de recorridos

Piloto académico de Ingeniería de Datos, Hermosillo. Permite elegir dos meses y comparar los fragmentos observados de la Línea 4 Centro en el cruce de Luis Donaldo Colosio y Solidaridad. El cierre comenzó el 2 de enero de 2025 y el paso a desnivel se inauguró el 25 de enero de 2026. [Anuncio municipal](https://www.hermosillo.gob.mx/noticias2018/imprimir.aspx?a=17097&template=print-article.htm).

## Ejecutar un clon público

~~~sh
git clone https://github.com/mariron42/une-colosio-versionado.git
cd une-colosio-versionado
docker compose up --build -d
~~~

[Mapa local](http://localhost:8766) · [Presentación](http://localhost:8766/presentacion.html). El modo público genera posiciones ficticias en una base local independiente.

## Ejecutar con los GPS autorizados

Se requiere una cuenta con acceso al [dataset privado](https://huggingface.co/datasets/Marcelinux/une-colosio-solidaridad) y la CLI de Hugging Face en el equipo. La autenticación y la descarga ocurren fuera del contenedor. La revisión fija el contenido utilizado en la entrega.

~~~sh
hf auth login
hf download Marcelinux/une-colosio-solidaridad --repo-type dataset --revision e9812c44698bc2c55662bfb8e289d24fcf036edc --local-dir datos-locales
docker compose -f compose.yaml -f compose.privado.yaml up --build -d
~~~

El segundo archivo de Compose monta los CSV en modo de solo lectura y usa un volumen independiente. El visor queda en el mismo puerto local. Para la demostración incremental y las pruebas:

~~~sh
docker compose exec rutas .venv/bin/python demo.py
docker compose exec rutas .venv/bin/python -m unittest -v
~~~

## Qué representa un mes

Se tomó el día 15 de cada mes entre diciembre de 2024 y febrero de 2026. El extractor selecciona hasta dos pasadas de unidades distintas en un corredor de 1.3 km alrededor del cruce, de norte a sur. Entre las candidatas escoge trazos con menor distancia de Hausdorff mediana frente a las otras pasadas válidas de ese día. El alias de unidad se reinicia en cada lote. Se conserva el instante UTC. Los 15 lotes incluyen 343 posiciones en 30 pasadas.

Cada versión candidata une posiciones consecutivas y conserva vínculos al lote y a sus fragmentos. El mapa muestra la calle de referencia, el cruce, ambas versiones y el tramo que queda fuera de un corredor de 40 metros alrededor de la otra geometría. El muestreo es más espaciado en algunos meses. Una diferencia puede responder a cobertura o interpolación. Para atribuir un desvío a la obra harían falta más días, sentidos y evidencia independiente. La capa vial de contexto procede del 15 de diciembre de 2024. [OpenStreetMap, atribución y licencia](https://www.openstreetmap.org/copyright).

## Flujo reproducible

Para la exposición, comparar el 15 de diciembre de 2024 con el 15 de enero de 2025 para ver el inicio de la obra. Después, elegir el 15 de enero y el 15 de febrero de 2026 para observar el periodo que incluye la reapertura. La tabla de evidencia indica cuántas posiciones respaldan cada trazo. La demo de terminal reproduce dos cargas y la repetición del segundo lote en una base temporal independiente del visor.

| Etapa | Grano y producto |
|---|---|
| Bronze | Una fila original por lote y ordinal. Checkpoint con huella de contenido y configuración. |
| Silver | Catálogo de rutas, posición única por ruta/unidad/instante, rechazo con motivo y fragmento continuo por unidad. |
| Gold | Versión inmutable por ruta y lote con padre, método y evidencia. Comparación consecutiva y registro de revisiones. |
| Visor | Gold y cartografía de fondo. Calcula además comparaciones entre meses no consecutivos al exportar. Descarga GeoJSON de las versiones y las diferencias consecutivas. |
| Operación | Una transacción por lote. Diez consultas de calidad, registros por etapa, rollback y reintento. |

Cada archivo en `sql/` contiene la definición y la carga de una tabla. La demo imprime las filas leídas, escritas y rechazadas y la huella completa de gold antes y después de repetir el lote. El rechazo de una fila conserva su contenido en bronze; un error fatal revierte el lote. Los cambios de catálogo y lotes tardíos se reconstruyen en una edición separada.

El repositorio público contiene software, generador sintético y pruebas. Los archivos GPS, los productos geográficos y la base de ejecución quedan fuera de Git y del contexto de construcción de Docker. Los scripts opcionales de preparación del dataset utilizan pandas, PyArrow y Shapely sobre el inventario privado de la tesis.
