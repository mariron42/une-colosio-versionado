CREATE TABLE IF NOT EXISTS silver.posicion(ruta VARCHAR,unidad VARCHAR,instante TIMESTAMPTZ,lon DOUBLE,lat DOUBLE,lote VARCHAR,fila INTEGER,PRIMARY KEY(ruta,unidad,instante));

-- carga
INSERT INTO silver.posicion VALUES (?,?,?,?,?,?,?) ON CONFLICT DO NOTHING RETURNING fila;
