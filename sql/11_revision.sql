CREATE TABLE IF NOT EXISTS gold.revision(version VARCHAR, fecha DATE, revisor VARCHAR, decision VARCHAR, nota VARCHAR, PRIMARY KEY(version,fecha,revisor));
-- carga
INSERT INTO gold.revision SELECT id,?::DATE,?,?,? FROM gold.version WHERE lote=? AND ruta=?;
