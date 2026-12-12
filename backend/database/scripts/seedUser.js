const path = require('path');
const bcrypt = require('bcrypt');

require('dotenv').config({ path: path.resolve(__dirname, '../../.env') });
const pool = require('../../src/utils/dbPool');

async function seedUser() {
  const username = 'owner_lintang';
  const password = 'secret_password123';
  const fullname = 'Pemilik Lintang Bakso';

  try {
    const hashed = await bcrypt.hash(password, 10);
    const id = 'user-owner_lintang';
    await pool.query(
      `INSERT INTO public.users (id, username, password, fullname)
       VALUES ($1, $2, $3, $4)
       ON CONFLICT (username) DO NOTHING`,
      [id, username, hashed, fullname]
    );
    console.log('✅ Akun demo owner_lintang siap di public.users.');
  } catch (err) {
    console.error('❌ Gagal seed akun demo:', err.message);
    process.exitCode = 1;
  } finally {
    await pool.end();
  }
}

seedUser();
