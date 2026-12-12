import { PGlite } from '@electric-sql/pglite';

let raw = '';
for await (const chunk of process.stdin) raw += chunk.toString('utf8');

const input = JSON.parse(raw);
const query = String(input.query || '').trim().replace(/;\s*$/, '');
const forbidden = /\b(insert|update|delete|merge|replace|create|alter|drop|truncate|grant|revoke|copy|call|do|prepare|execute|deallocate|listen|notify|vacuum|analyze|refresh|comment|security|set_config|pg_read_file|pg_write_file|lo_import|lo_export|dblink|postgres_fdw|file_fdw)\b/i;

if (!/^(select|with)\b/i.test(query) || query.includes(';') || forbidden.test(query)) {
  process.stdout.write(JSON.stringify({ error: 'Разрешён только один read-only SELECT/WITH запрос.' }));
  process.exit(0);
}

const db = new PGlite();
try {
  // The dataset is trusted course content. It is loaded into a fresh ephemeral DB.
  await db.exec(String(input.datasetSql || ''));
  await db.exec("SET statement_timeout = '3000ms'");
  await db.exec('BEGIN READ ONLY');
  let result;
  try {
    result = await db.query(query);
  } finally {
    await db.exec('ROLLBACK');
  }
  const rows = result.rows || [];
  if (rows.length > 200) {
    process.stdout.write(JSON.stringify({ error: 'Запрос вернул больше 200 строк. Добавь фильтр или LIMIT.' }));
  } else {
    const columns = (result.fields || []).map(field => field.name);
    const values = rows.map(row => columns.map(column => {
      const value = row[column];
      return typeof value === 'bigint' ? value.toString() : value;
    }));
    process.stdout.write(JSON.stringify({ columns, rows: values, row_count: values.length }));
  }
} catch (error) {
  const message = String(error?.message || 'SQL runtime error').replace(/[\r\n]+/g, ' ').slice(0, 240);
  process.stdout.write(JSON.stringify({ error: `PostgreSQL error: ${message}` }));
} finally {
  await db.close();
}
