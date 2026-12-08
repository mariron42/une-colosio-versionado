CREATE TABLE IF NOT EXISTS silver.rechazo(lote VARCHAR,fila INTEGER,motivo VARCHAR,PRIMARY KEY(lote,fila));

-- carga
INSERT INTO silver.rechazo VALUES (?,?,?);
