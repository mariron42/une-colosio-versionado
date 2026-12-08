-- Cada consulta devuelve exclusivamente infracciones.
SELECT * FROM silver.posicion WHERE NOT (lon BETWEEN -180 AND 180 AND lat BETWEEN -90 AND 90);
SELECT * FROM silver.posicion WHERE instante IS NULL OR unidad IS NULL;
SELECT ruta,unidad,instante FROM silver.posicion GROUP BY ALL HAVING count(*) > 1;
SELECT p.* FROM silver.posicion p ANTI JOIN silver.ruta r USING(ruta);
SELECT * FROM silver.trayectoria WHERE puntos < 2 OR fin <= inicio;
SELECT v.* FROM gold.version v LEFT JOIN gold.version p ON v.padre=p.id WHERE v.padre IS NOT NULL AND (p.id IS NULL OR p.ruta<>v.ruta OR p.instante>=v.instante);
SELECT e.* FROM gold.evidencia e ANTI JOIN silver.trayectoria t ON e.trayectoria=t.id;
SELECT v.* FROM gold.version v ANTI JOIN gold.evidencia e ON v.id=e.version;
SELECT c.* FROM gold.comparacion c LEFT JOIN gold.version v ON v.id=c.destino WHERE v.id IS NULL OR v.padre IS DISTINCT FROM c.origen;
SELECT c.* FROM bronze.crudo c LEFT JOIN silver.posicion p USING(lote,fila) LEFT JOIN silver.rechazo r USING(lote,fila) WHERE (p.fila IS NULL)=(r.fila IS NULL);
