CREATE TABLE IF NOT EXISTS ops.bitacora(corrida VARCHAR,lote VARCHAR,paso VARCHAR,inicio TIMESTAMPTZ,fin TIMESTAMPTZ,leidas INTEGER,escritas INTEGER,rechazadas INTEGER,estado VARCHAR,detalle VARCHAR);

-- carga
INSERT INTO ops.bitacora VALUES (?,?,?,?,?,?,?,?,?,?);
