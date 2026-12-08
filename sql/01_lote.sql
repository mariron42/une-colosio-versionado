CREATE TABLE IF NOT EXISTS bronze.lote(nombre VARCHAR PRIMARY KEY, huella VARCHAR NOT NULL, contexto VARCHAR NOT NULL, publicado TIMESTAMPTZ DEFAULT current_timestamp);

-- carga
INSERT INTO bronze.lote(nombre,huella,contexto) VALUES (?,?,?);
