-- Opt-in local demo. Stable IDs, owned records, no updates to orders or inventory.
BEGIN;
SELECT pg_advisory_xact_lock(53202640);
CREATE TEMP TABLE demo_categories (id integer, label text, names text[], products text[], units text, base integer, step integer, price numeric) ON COMMIT DROP;
INSERT INTO demo_categories VALUES
(1,'Supermarket',ARRAY['Seroja Grocer','Taman Mutiara Market','Jaya Corner Grocer','Cempaka Daily','Awan Pantry','Seri Pagi Grocer','Kota Runcit','Bunga Raya Market'],ARRAY['White rice','Brown rice','Rolled oats','Dried noodles','Rice flour','Light soy sauce','Coconut milk'],'G',200,50,7),
(2,'Produce',ARRAY['Kebun Selatan','Laman Hijau','Bakul Desa','Pandan Produce','Daun Muda','Pasar Sinar'],ARRAY['Broccoli','Cauliflower','Cherry tomatoes','Sweet potatoes','Bananas','Guava','Baby spinach'],'G',200,25,6),
(3,'Bakery',ARRAY['Roti Senja','Dapur Gandum','Pagi Bakes','Kedai Kerak','Oven Jiran'],ARRAY['Sourdough loaf','Pandan buns','Butter croissants','Banana muffins','Sesame rolls','Wholemeal loaf','Coconut pastries'],'G',220,25,11),
(4,'Restaurant',ARRAY['Nasi Sore','Dapur Melur','Kuali Kita','Selera Taman','Meja Selatan'],ARRAY['Nasi lemak set','Mee goreng','Kampung fried rice','Curry vegetable bowl','Chicken rice set','Tofu rice bowl','Laksa vegetable set'],'G',300,25,16),
(5,'Meat and poultry',ARRAY['Ayam Jiran','Segar Potong','Dapur Protein','Pasar Daging Selatan'],ARRAY['Chicken breast','Chicken thigh','Whole chicken','Beef mince','Beef brisket','Lamb shoulder','Chicken wings'],'G',400,50,20),
(6,'Seafood',ARRAY['Pesisir Fish Market','Jeti Fresh','Laut Selatan'],ARRAY['Prawns','Mackerel','Squid','Clams','Red snapper','Fish balls','Dried anchovies'],'G',250,50,19),
(7,'Convenience',ARRAY['Singgah Mart','Jiran Express','Runcit Pantas','Saku Market','Bekal Corner'],ARRAY['Potato crisps','Oat biscuits','Roasted peanuts','Instant noodles','Rice crackers','Dried mango','Granola pouch'],'G',100,15,5),
(8,'Café',ARRAY['Kopi Laman','Titik Pagi Café','Cawan Selatan','Ruang Kopi'],ARRAY['Iced black coffee','Iced latte','Cold brew','Pandan milk','Lemon iced tea','Chocolate milk','Honey oat drink'],'ML',250,25,10);

CREATE TEMP TABLE demo_merchants ON COMMIT DROP AS
SELECT category.*, stores.name AS store_name, stores.n::int AS pack_index,
       row_number() OVER (ORDER BY category.id, stores.n)::int AS merchant_no
FROM demo_categories category
CROSS JOIN LATERAL unnest(names) WITH ORDINALITY AS stores(name,n);

CREATE TEMP TABLE demo_stores ON COMMIT DROP AS
SELECT *, md5('platera/showcase/user/' || merchant_no)::uuid AS owner_id,
          md5('platera/showcase/store/' || merchant_no)::uuid AS store_id
FROM demo_merchants;

INSERT INTO app_user(id,email,role,password_hash,merchant_approval)
SELECT owner_id, 'showcase-' || lpad(merchant_no::text,2,'0') || '@example.invalid',
       'MERCHANT', '{bcrypt}$2a$10$DQt5Wz4TtQUCosKOI47fFOW1CuLjfRZyjKHSNK6VcFCJlYO/c73W2', 'APPROVED'
FROM demo_stores
ON CONFLICT (id) DO NOTHING;

INSERT INTO store(id,merchant_id,name,city,description,pickup_instructions)
SELECT store_id, owner_id, store_name, 'Johor Bahru', label || ' · PLATERA demonstration store',
       'Show the order on your phone at the pickup counter.'
FROM demo_stores ON CONFLICT (id) DO NOTHING;

CREATE TEMP TABLE demo_products ON COMMIT DROP AS
SELECT store.*, item.name, item.n, (base + step * (pack_index - 1))::numeric AS quantity,
       md5('platera/showcase/product/' || merchant_no || '/' || item.n)::uuid AS product_id
FROM demo_stores store CROSS JOIN LATERAL unnest(products) WITH ORDINALITY AS item(name,n);

INSERT INTO product(id,merchant_id,ingredient_id,name,package_quantity,package_unit,category,description)
SELECT product_id, owner_id, ingredient.id, name || ' · ' || quantity || ' ' || lower(units),
       quantity, units, label, 'Surplus grocery demo offer. Collect at the store during the selected pickup window.'
FROM demo_products products
LEFT JOIN ingredient ON ingredient.canonical_name=CASE lower(products.name)
  WHEN 'sweet potatoes' THEN 'sweet potato'
  WHEN 'prawns' THEN 'prawn'
  WHEN 'beef mince' THEN 'minced beef'
  ELSE lower(products.name) END
ON CONFLICT (id) DO NOTHING;

CREATE TEMP TABLE demo_offers ON COMMIT DROP AS
SELECT products.*, batch,
       md5('platera/showcase/listing/' || product_id || '/' || batch)::uuid AS listing_id
FROM demo_products products CROSS JOIN generate_series(1,2) AS batch;

INSERT INTO listing(id,store_id,product_id,original_price,discounted_price,expires_at,active)
SELECT listing_id,store_id,product_id, price + n * .75 + batch,
       round((price + n * .75 + batch) * (0.52 + (n % 4)*0.06),2),
       now() + (batch + 2) * interval '1 day' + n * interval '1 hour',true
FROM demo_offers
ON CONFLICT (id) DO UPDATE SET expires_at=excluded.expires_at
WHERE listing.expires_at <= now() AND listing.active
  AND NOT EXISTS (SELECT 1 FROM marketplace_order_line line WHERE line.listing_id=listing.id);

INSERT INTO inventory(listing_id,on_hand,reserved)
SELECT listing_id, 4 + (merchant_no + n + batch) % 12, 0
FROM demo_offers ON CONFLICT (listing_id) DO NOTHING;

INSERT INTO pickup_slot(id,store_id,starts_at,ends_at,capacity)
SELECT md5('platera/showcase/pickup/' || store_id || '/' || (current_date + day) || '/' || hours)::uuid,
       store_id, ((current_date + day) + make_time(hours,0,0)) AT TIME ZONE 'Asia/Kuala_Lumpur',
       ((current_date + day) + make_time(hours+1,0,0)) AT TIME ZONE 'Asia/Kuala_Lumpur', 18
FROM demo_stores CROSS JOIN generate_series(1,3) day CROSS JOIN unnest(ARRAY[12,17,19]) hours
ON CONFLICT DO NOTHING;

SELECT (SELECT count(*) FROM app_user WHERE id IN (SELECT owner_id FROM demo_stores) AND merchant_approval='APPROVED') AS merchants,
       (SELECT count(*) FROM store WHERE id IN (SELECT store_id FROM demo_stores)) AS stores,
       (SELECT count(*) FROM product WHERE id IN (SELECT product_id FROM demo_products)) AS products,
       (SELECT count(*) FROM listing WHERE id IN (SELECT listing_id FROM demo_offers) AND active AND expires_at > now()) AS active_listings,
       (SELECT count(DISTINCT label) FROM demo_categories) AS categories,
       (SELECT count(DISTINCT ingredient_id) FROM product WHERE id IN (SELECT product_id FROM demo_products)) AS mapped_ingredients;
COMMIT;
