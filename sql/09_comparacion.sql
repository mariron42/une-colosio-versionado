CREATE TABLE IF NOT EXISTS gold.comparacion(origen VARCHAR,destino VARCHAR PRIMARY KEY,tolerancia_m DOUBLE,agregados_m DOUBLE,retirados_m DOUBLE,diferencias JSON);

-- carga
INSERT INTO gold.comparacion VALUES (?,?,?,?,?,?);
