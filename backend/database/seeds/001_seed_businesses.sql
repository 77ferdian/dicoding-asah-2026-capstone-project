-- ============================================================
-- SEED: Businesses (Lintang Bakso + Kompetitor)
-- ============================================================
INSERT INTO businesses (name, is_main, rating, lat, lng, address) VALUES
  ('Bakso Lintang',    TRUE,  4.7, -7.3175289, 112.7222690, 'Jl. Ketintang Madya II No.1B, Karah, Kec. Jambangan, Surabaya, Jawa Timur 60232'),
  ('Bakso Mas Roy',    FALSE, 3.7, -7.2922527, 112.7810580, 'Jl. Dr. Ir. H. Soekarno, Klampis Ngasem, Kec. Sukolilo, Surabaya, Jawa Timur 60117'),
  ('Bakso Omen Again', FALSE, 4.6, -7.2843461, 112.7005948, 'Jl. Raya Darmo Baru Barat No.19-I, Sonokwijenan, Kec. Sukomanunggal, Surabaya, Jawa Timur 60189'),
  ('Bakso Pratama',    FALSE, 4.6, -7.2842517, 112.7082558, 'Jl. Raya Dukuh Kupang Barat No.111A, Dukuh Kupang, Kec. Dukuhpakis, Surabaya, Jawa Timur 60189'),
  ('Bakso So''un & Mie Ayam "Mojopahit"', FALSE, 4.6, -7.2592150, 112.7316017, 'Jl. Anjasmoro No.5b, Sawahan, Kec. Sawahan, Surabaya, Jawa Timur 60251'),
  ('Bakso Solo & Mie Ayam Bakso Goyang Lidah Pak Tris', FALSE, 4.6, -7.2926469, 112.7417471, 'Jl. Darmokali No.1E, Darmo, Kec. Wonokromo, Surabaya, Jawa Timur 60241')
ON CONFLICT DO NOTHING;
