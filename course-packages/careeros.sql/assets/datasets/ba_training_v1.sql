CREATE TABLE customers(id INTEGER PRIMARY KEY, name TEXT NOT NULL, country TEXT NOT NULL);
INSERT INTO customers VALUES(1,'Anna','PL'),(2,'Mark','DE'),(3,'Mila','PL'),(4,'Jonas','NL'),(5,'Owen','PL');
CREATE TABLE orders(id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL, total NUMERIC NOT NULL, status TEXT NOT NULL, created_at DATE NOT NULL);
INSERT INTO orders VALUES(101,1,80,'paid','2026-02-01'),(102,1,100,'paid','2026-02-02'),(103,2,120,'paid','2026-02-03'),(104,4,45,'pending','2026-02-04'),(105,4,20,'cancelled','2026-02-05');
CREATE TABLE order_items(id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL, product_id INTEGER NOT NULL, line_total NUMERIC NOT NULL);
INSERT INTO order_items VALUES(1,101,10,30),(2,101,11,50),(3,102,12,100),(4,103,10,120),(5,104,13,45),(6,105,14,20);
CREATE TABLE staging_orders(id INTEGER PRIMARY KEY, source_order_id TEXT, customer_id INTEGER, amount NUMERIC, status TEXT, imported_at TIMESTAMP);
INSERT INTO staging_orders VALUES(1,'ext-A',1,80,'paid','2026-02-01'),(2,'ext-B',2,120,'shipped','2026-02-02'),(3,'ext-B',3,NULL,'paid','2026-02-03'),(4,NULL,99,-10,'pending','2026-02-04');
