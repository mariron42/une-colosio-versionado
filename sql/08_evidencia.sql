CREATE TABLE IF NOT EXISTS gold.evidencia(version VARCHAR,trayectoria VARCHAR,PRIMARY KEY(version,trayectoria));

-- carga
INSERT INTO gold.evidencia
SELECT v.id, t.id
FROM gold.version v
JOIN silver.trayectoria t ON t.lote = v.lote AND t.ruta = v.ruta
WHERE v.id = ?;
