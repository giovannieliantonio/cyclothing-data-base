-- DDL extraído (read-only) del esquema real de PostgreSQL 'cyclothing'.
-- Requiere PostgreSQL 14+. NO contiene datos ni credenciales.
-- Tablas y PKs primero; claves foráneas al final.
-- Para baja lógica ver schema/migration_qa.sql.

CREATE SEQUENCE IF NOT EXISTS "cambia_precio_id_cambia_precio_seq";
CREATE SEQUENCE IF NOT EXISTS "direccion_id_direccion_seq";
CREATE SEQUENCE IF NOT EXISTS "marca_id_marca_seq";
CREATE SEQUENCE IF NOT EXISTS "metodo_pago_id_metodo_pago_seq";
CREATE SEQUENCE IF NOT EXISTS "modo_entrega_id_modo_entrega_seq";
CREATE SEQUENCE IF NOT EXISTS "pedido_id_pedido_seq";
CREATE SEQUENCE IF NOT EXISTS "puja_ganadora_id_puja_ganadora_seq";
CREATE SEQUENCE IF NOT EXISTS "puja_id_puja_seq";
CREATE SEQUENCE IF NOT EXISTS "reserva_id_reserva_seq";
CREATE SEQUENCE IF NOT EXISTS "ropa_codigo_prenda_seq";
CREATE SEQUENCE IF NOT EXISTS "subasta_id_subasta_seq";
CREATE SEQUENCE IF NOT EXISTS "telefono_id_telefono_seq";
CREATE SEQUENCE IF NOT EXISTS "tipo_ropa_id_tipo_ropa_seq";

CREATE TABLE "cambia_precio" (
    "id_cambia_precio" integer NOT NULL DEFAULT nextval('cambia_precio_id_cambia_precio_seq'::regclass),
    "id_puja" integer NOT NULL,
    "precio_anterior" numeric(10,2) NOT NULL,
    "precio_nuevo" numeric(10,2) NOT NULL,
    "fecha_cambio" timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY ("id_cambia_precio")
);

CREATE TABLE "cliente" (
    "rut_cliente" varchar(12) NOT NULL,
    "nombre" varchar(100) NOT NULL,
    "apellido" varchar(100) NOT NULL,
    PRIMARY KEY ("rut_cliente")
);

CREATE TABLE "despacho" (
    "id_pedido" integer NOT NULL,
    "id_direccion" integer,
    "estado" varchar(50) NOT NULL,
    "fecha_envio" timestamp,
    "fecha_entrega" timestamp,
    PRIMARY KEY ("id_pedido")
);

CREATE TABLE "detalle_pedido" (
    "id_pedido" integer NOT NULL,
    "codigo_prenda" integer NOT NULL,
    "precio_venta" numeric(10,2) NOT NULL,
    PRIMARY KEY ("id_pedido", "codigo_prenda")
);

CREATE TABLE "direccion" (
    "id_direccion" integer NOT NULL DEFAULT nextval('direccion_id_direccion_seq'::regclass),
    "rut_cliente" varchar(12) NOT NULL,
    "calle" varchar(150),
    "numero" varchar(20),
    "ciudad" varchar(100),
    "region" varchar(100),
    PRIMARY KEY ("id_direccion")
);

CREATE TABLE "marca" (
    "id_marca" integer NOT NULL DEFAULT nextval('marca_id_marca_seq'::regclass),
    "nombre_marca" varchar(100) NOT NULL,
    PRIMARY KEY ("id_marca")
);

CREATE TABLE "metodo_pago" (
    "id_metodo_pago" integer NOT NULL DEFAULT nextval('metodo_pago_id_metodo_pago_seq'::regclass),
    "metodo_pago" varchar(100) NOT NULL,
    PRIMARY KEY ("id_metodo_pago")
);

CREATE TABLE "modo_entrega" (
    "id_modo_entrega" integer NOT NULL DEFAULT nextval('modo_entrega_id_modo_entrega_seq'::regclass),
    "modo_entrega" varchar(100) NOT NULL,
    PRIMARY KEY ("id_modo_entrega")
);

CREATE TABLE "pedido" (
    "id_pedido" integer NOT NULL DEFAULT nextval('pedido_id_pedido_seq'::regclass),
    "id_metodo_pago" integer NOT NULL,
    "id_modo_entrega" integer NOT NULL,
    "rut_cliente" varchar(12) NOT NULL,
    "estado_pedido" varchar(50) NOT NULL,
    "descuento_monto" numeric(10,2) DEFAULT 0,
    "fecha_pedido" timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY ("id_pedido")
);

CREATE TABLE "puja" (
    "id_puja" integer NOT NULL DEFAULT nextval('puja_id_puja_seq'::regclass),
    "id_subasta" integer NOT NULL,
    "rut_cliente" varchar(12) NOT NULL,
    "fecha_hora" timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "monto_ofertado" numeric(10,2) NOT NULL,
    PRIMARY KEY ("id_puja")
);

CREATE TABLE "puja_ganadora" (
    "id_puja_ganadora" integer NOT NULL DEFAULT nextval('puja_ganadora_id_puja_ganadora_seq'::regclass),
    "id_puja" integer NOT NULL,
    "fecha_cierre" timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY ("id_puja_ganadora")
);

CREATE TABLE "reserva" (
    "id_reserva" integer NOT NULL DEFAULT nextval('reserva_id_reserva_seq'::regclass),
    "rut_cliente" varchar(12) NOT NULL,
    "codigo_prenda" integer NOT NULL,
    "confirmacion" boolean DEFAULT false,
    "monto" numeric(10,2) NOT NULL,
    "fecha_reserva" timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY ("id_reserva")
);

CREATE TABLE "ropa" (
    "codigo_prenda" integer NOT NULL DEFAULT nextval('ropa_codigo_prenda_seq'::regclass),
    "id_marca" integer NOT NULL,
    "id_tipo_ropa" integer NOT NULL,
    "precio" numeric(10,2) NOT NULL,
    "estado" varchar(50) NOT NULL,
    PRIMARY KEY ("codigo_prenda")
);

CREATE TABLE "subasta" (
    "id_subasta" integer NOT NULL DEFAULT nextval('subasta_id_subasta_seq'::regclass),
    "codigo_prenda" integer NOT NULL,
    "precio_base" numeric(10,2) NOT NULL,
    "fecha_inicio" timestamp NOT NULL,
    "fecha_fin" timestamp NOT NULL,
    "estado" varchar(50) NOT NULL,
    PRIMARY KEY ("id_subasta")
);

CREATE TABLE "telefono" (
    "id_telefono" integer NOT NULL DEFAULT nextval('telefono_id_telefono_seq'::regclass),
    "rut_cliente" varchar(12) NOT NULL,
    "numero" varchar(20) NOT NULL,
    PRIMARY KEY ("id_telefono")
);

CREATE TABLE "tipo_ropa" (
    "id_tipo_ropa" integer NOT NULL DEFAULT nextval('tipo_ropa_id_tipo_ropa_seq'::regclass),
    "nombre_tipo" varchar(100) NOT NULL,
    PRIMARY KEY ("id_tipo_ropa")
);

ALTER TABLE "cambia_precio" ADD CONSTRAINT "cambia_precio_id_puja_fkey" FOREIGN KEY ("id_puja") REFERENCES "puja" ("id_puja");
ALTER TABLE "despacho" ADD CONSTRAINT "despacho_id_direccion_fkey" FOREIGN KEY ("id_direccion") REFERENCES "direccion" ("id_direccion");
ALTER TABLE "despacho" ADD CONSTRAINT "despacho_id_pedido_fkey" FOREIGN KEY ("id_pedido") REFERENCES "pedido" ("id_pedido") ON DELETE CASCADE;
ALTER TABLE "detalle_pedido" ADD CONSTRAINT "detalle_pedido_codigo_prenda_fkey" FOREIGN KEY ("codigo_prenda") REFERENCES "ropa" ("codigo_prenda");
ALTER TABLE "detalle_pedido" ADD CONSTRAINT "detalle_pedido_id_pedido_fkey" FOREIGN KEY ("id_pedido") REFERENCES "pedido" ("id_pedido") ON DELETE CASCADE;
ALTER TABLE "direccion" ADD CONSTRAINT "direccion_rut_cliente_fkey" FOREIGN KEY ("rut_cliente") REFERENCES "cliente" ("rut_cliente") ON DELETE CASCADE;
ALTER TABLE "pedido" ADD CONSTRAINT "pedido_id_metodo_pago_fkey" FOREIGN KEY ("id_metodo_pago") REFERENCES "metodo_pago" ("id_metodo_pago");
ALTER TABLE "pedido" ADD CONSTRAINT "pedido_id_modo_entrega_fkey" FOREIGN KEY ("id_modo_entrega") REFERENCES "modo_entrega" ("id_modo_entrega");
ALTER TABLE "pedido" ADD CONSTRAINT "pedido_rut_cliente_fkey" FOREIGN KEY ("rut_cliente") REFERENCES "cliente" ("rut_cliente");
ALTER TABLE "puja" ADD CONSTRAINT "puja_id_subasta_fkey" FOREIGN KEY ("id_subasta") REFERENCES "subasta" ("id_subasta") ON DELETE CASCADE;
ALTER TABLE "puja" ADD CONSTRAINT "puja_rut_cliente_fkey" FOREIGN KEY ("rut_cliente") REFERENCES "cliente" ("rut_cliente");
ALTER TABLE "puja_ganadora" ADD CONSTRAINT "puja_ganadora_id_puja_fkey" FOREIGN KEY ("id_puja") REFERENCES "puja" ("id_puja") ON DELETE CASCADE;
ALTER TABLE "reserva" ADD CONSTRAINT "reserva_codigo_prenda_fkey" FOREIGN KEY ("codigo_prenda") REFERENCES "ropa" ("codigo_prenda");
ALTER TABLE "reserva" ADD CONSTRAINT "reserva_rut_cliente_fkey" FOREIGN KEY ("rut_cliente") REFERENCES "cliente" ("rut_cliente");
ALTER TABLE "ropa" ADD CONSTRAINT "ropa_id_marca_fkey" FOREIGN KEY ("id_marca") REFERENCES "marca" ("id_marca");
ALTER TABLE "ropa" ADD CONSTRAINT "ropa_id_tipo_ropa_fkey" FOREIGN KEY ("id_tipo_ropa") REFERENCES "tipo_ropa" ("id_tipo_ropa");
ALTER TABLE "subasta" ADD CONSTRAINT "subasta_codigo_prenda_fkey" FOREIGN KEY ("codigo_prenda") REFERENCES "ropa" ("codigo_prenda");
ALTER TABLE "telefono" ADD CONSTRAINT "telefono_rut_cliente_fkey" FOREIGN KEY ("rut_cliente") REFERENCES "cliente" ("rut_cliente") ON DELETE CASCADE;
