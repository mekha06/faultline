CREATE DATABASE users_db;
CREATE DATABASE products_db;
CREATE DATABASE orders_db;
CREATE DATABASE payments_db;
\connect users_db
CREATE TABLE users(id serial PRIMARY KEY,name text NOT NULL);
INSERT INTO users(name) VALUES ('Demo Customer');
\connect products_db
CREATE TABLE products(id serial PRIMARY KEY,name text NOT NULL,price_cents integer NOT NULL CHECK(price_cents>0),stock integer NOT NULL CHECK(stock>=0));
INSERT INTO products(name,price_cents,stock) VALUES ('Keyboard',2500,100),('Mouse',1500,100);
\connect orders_db
CREATE TABLE orders(id serial PRIMARY KEY,user_id integer NOT NULL,product_id integer NOT NULL,quantity integer NOT NULL,amount_cents integer NOT NULL,status text NOT NULL);
\connect payments_db
CREATE TABLE payments(id serial PRIMARY KEY,order_id integer UNIQUE NOT NULL,amount_cents integer NOT NULL);
