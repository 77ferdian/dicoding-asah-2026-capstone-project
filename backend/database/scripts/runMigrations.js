const fs = require('fs');
const path = require('path');

require('dotenv').config({ path: path.resolve(__dirname, '../../.env') });
const pool = require('../../src/utils/dbPool');

async function runMigrations() {
  const migrationPath = path.resolve(__dirname, '../migrations/002_medallion_schema.sql');
  const sql = fs.readFileSync(migrationPath, 'utf8');

  console.log('Menjalankan migrasi Medallion schema (002_medallion_schema.sql)...');
  try {
    await pool.query(sql);
    console.log('✅ Migrasi Medallion schema berhasil dijalankan!');
  } catch (err) {
    console.error(`❌ Gagal menjalankan migrasi (${err.code || 'ERROR'}): ${err.message}`);
    if (err.code === '28P01') {
      console.error('👉 Periksa PGUSER dan PGPASSWORD pada backend/.env agar sesuai dengan PostgreSQL lokal Anda.');
    } else if (err.code === '3D000') {
      console.error('👉 Database belum dibuat. Buat database sesuai PGDATABASE di backend/.env terlebih dahulu.');
    } else if (err.code === 'ECONNREFUSED') {
      console.error('👉 Pastikan service PostgreSQL lokal sedang berjalan di host/port yang sesuai.');
    }
    process.exitCode = 1;
  } finally {
    await pool.end();
  }
}

runMigrations();
