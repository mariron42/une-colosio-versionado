CREATE TABLE IF NOT EXISTS silver.trayectoria(id VARCHAR PRIMARY KEY,lote VARCHAR,ruta VARCHAR,unidad VARCHAR,inicio TIMESTAMPTZ,fin TIMESTAMPTZ,puntos INTEGER,geometria JSON);

-- carga
INSERT INTO silver.trayectoria VALUES (?,?,?,?,?,?,?,?);
