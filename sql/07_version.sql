CREATE TABLE IF NOT EXISTS gold.version(id VARCHAR PRIMARY KEY,padre VARCHAR,ruta VARCHAR,lote VARCHAR,instante TIMESTAMPTZ,metodo VARCHAR,metros DOUBLE,estado VARCHAR,geometria JSON);

-- carga
INSERT INTO gold.version VALUES (?,?,?,?,?,?,?,?,?);
