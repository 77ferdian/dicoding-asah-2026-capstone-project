const { Pool } = require('pg');

// SSL hanya diperlukan untuk host jarak jauh (mis. AWS RDS yang mewajibkan TLS).
// Postgres di Docker (`postgres`) dan localhost tidak menyediakan SSL, jadi
// jangan paksa SSL untuk host lokal — kalau dipaksa, koneksi selalu gagal
// dengan "The server does not support SSL connections".
// Paksa SSL kapan pun dengan env PGSSL=true.
const LOCAL_HOSTS = ['postgres', 'localhost', '127.0.0.1'];
const useSsl = process.env.PGSSL === 'true'
  || (process.env.NODE_ENV === 'production' && !LOCAL_HOSTS.includes(process.env.PGHOST));

const pool = new Pool({
  host: process.env.PGHOST,
  port: parseInt(process.env.PGPORT, 10) || 5432,
  database: process.env.PGDATABASE,
  user: process.env.PGUSER,
  password: process.env.PGPASSWORD,
  max: 10,
  idleTimeoutMillis: 30000,
  ssl: useSsl ? { rejectUnauthorized: false } : false,
});

pool.on('error', (err) => {
  console.error('PostgreSQL Pool Error:', err);
});

module.exports = pool;
