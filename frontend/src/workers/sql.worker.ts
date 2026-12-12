import { PGlite } from '@electric-sql/pglite';

type RunMessage = { datasetSql: string; query: string };

type RunResult =
  | { ok: true; columns: string[]; rows: unknown[][]; row_count: number }
  | { ok: false; error: string };

self.onmessage = async (event: MessageEvent<RunMessage>) => {
  const { datasetSql, query } = event.data;
  let db: PGlite | undefined;
  try {
    db = new PGlite();
    await db.exec(datasetSql);
    await db.exec("SET statement_timeout = '3500ms'");
    await db.exec('BEGIN READ ONLY');
    let result;
    try {
      result = await db.query(query);
    } finally {
      await db.exec('ROLLBACK');
    }
    const columns = (result.fields || []).map((field) => field.name);
    const rows = (result.rows || []).map((row) =>
      columns.map((column) => {
        const value = (row as Record<string, unknown>)[column];
        return typeof value === 'bigint' ? value.toString() : value;
      }),
    );
    if (rows.length > 200) {
      self.postMessage({ ok: false, error: 'Запрос вернул больше 200 строк. Добавь фильтр или LIMIT.' } satisfies RunResult);
    } else {
      self.postMessage({ ok: true, columns, rows, row_count: rows.length } satisfies RunResult);
    }
  } catch (error) {
    const message = String((error as Error)?.message || 'SQL runtime error').replace(/[\r\n]+/g, ' ').slice(0, 240);
    self.postMessage({ ok: false, error: message } satisfies RunResult);
  } finally {
    await db?.close().catch(() => undefined);
  }
};
