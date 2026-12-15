-- Расширения, нужные NetScope (ADF §1): PostGIS — геометрия объектов,
-- pg_trgm — омнипоиск. btree_gist не создаётся: по inet/cidr он запрещён,
-- для inet используется GiST с явным inet_ops.
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
