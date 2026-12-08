CREATE TABLE IF NOT EXISTS bronze.crudo(lote VARCHAR, fila INTEGER, contenido JSON, PRIMARY KEY(lote,fila));

-- carga
INSERT INTO bronze.crudo VALUES (?,?,?);
