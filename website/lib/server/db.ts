// Server only: the MySQL connection pool and a small helper to run the statements in lib/sql.ts.
import mysql from "mysql2/promise";
import { SQL, type SqlName } from "@/lib/sql";

type Params = Record<string, string | number | boolean | null | undefined>;
type Runner = Pick<mysql.Pool, "query"> | mysql.PoolConnection;

/** Thrown with a message that is safe to show on the page. */
export class UserFacingError extends Error {
  status: number;
  constructor(message: string, status = 400) {
    super(message);
    this.status = status;
  }
}

declare global {
  // Keep one pool across hot reloads in development.
  var mocktasticDb: { pool: mysql.Pool; settings: string } | undefined;
}

const LOCAL_HOSTS = new Set(["localhost", "127.0.0.1", "::1"]);

function pool(): mysql.Pool {
  if (process.env.DB_PASSWORD === undefined) {
    throw new UserFacingError("Database settings are missing. Create website/.env.local (see website/README.md).", 500);
  }
  const host = process.env.DB_HOST || "localhost";
  const options: mysql.PoolOptions = {
    host,
    port: Number(process.env.DB_PORT || 3306),
    user: process.env.DB_USER || "root",
    password: process.env.DB_PASSWORD,
    database: process.env.DB_NAME || "mocktastic",
    connectionLimit: 5,
    namedPlaceholders: true, // lib/sql.ts uses :name placeholders
    decimalNumbers: true, // DECIMAL columns come back as numbers, not strings
    dateStrings: true, // DATETIME columns come back as text
    charset: "utf8mb4",
    // MySQL 8 logins (caching_sha2_password) need the server's public key. Fetching it is only
    // safe when nobody can sit between us and the server, so allow it for this computer only.
    allowPublicKeyRetrieval: LOCAL_HOSTS.has(host),
  };
  // A hosted MySQL server (for the Vercel deployment) needs an encrypted connection.
  // DB_SSL_CA holds the provider's CA certificate (PEM text); DB_SSL=true uses the usual public CAs.
  const ca = process.env.DB_SSL_CA?.replace(/\\n/g, "\n");
  if (ca) options.ssl = { ca, rejectUnauthorized: true };
  else if (process.env.DB_SSL === "true") options.ssl = { rejectUnauthorized: true };
  // Rebuild the pool if .env.local changed since it was made.
  const settings = JSON.stringify(options);
  if (globalThis.mocktasticDb?.settings !== settings) {
    globalThis.mocktasticDb?.pool.end().catch(() => {});
    globalThis.mocktasticDb = { pool: mysql.createPool(options), settings };
  }
  return globalThis.mocktasticDb.pool;
}

function statement(name: SqlName): string {
  const text = SQL[name].trim();
  if (!text) throw new UserFacingError(`SQL.${name} is not written yet. Add it in website/lib/sql.ts.`, 501);
  return text;
}

// mysql2 rejects undefined values; send them as NULL.
function clean(params: Params): mysql.QueryValues {
  return Object.fromEntries(Object.entries(params).map(([key, value]) => [key, value === undefined ? null : value]));
}

type MysqlError = { code?: string; errno?: number; sqlMessage?: string; sqlState?: string };

/** Turns a MySQL error into a message for the page, keeping the database's own wording where it helps. */
function explain(name: SqlName, error: unknown): Error {
  if (error instanceof UserFacingError) return error;
  const e = error as MysqlError;
  if (e.code === "ECONNREFUSED") return new UserFacingError("Can't reach MySQL. Is the server running?", 503);
  if (e.code === "ER_ACCESS_DENIED_ERROR") return new UserFacingError("MySQL refused the login. Check DB_USER and DB_PASSWORD in website/.env.local.", 503);
  if (e.code === "ER_BAD_DB_ERROR") return new UserFacingError("The mocktastic database doesn't exist yet. Run sql/01-06 first.", 503);
  if (e.sqlState === "45000" && e.sqlMessage) return new UserFacingError(e.sqlMessage); // your SIGNAL messages
  if (e.code === "ER_DUP_ENTRY") return new UserFacingError("That already exists.", 409);
  if (e.errno === 3819) return new UserFacingError(`A value breaks a CHECK rule: ${e.sqlMessage}`);
  if (e.code === "ER_NO_REFERENCED_ROW_2") return new UserFacingError("That refers to something that doesn't exist.");
  if (e.code === "ER_ROW_IS_REFERENCED_2") return new UserFacingError("Other rows still use this, so it can't be deleted.");
  if (e.sqlMessage) return new UserFacingError(`SQL.${name} failed: ${e.sqlMessage}`, 500);
  return error instanceof Error ? error : new Error(String(error));
}

/** Runs a SELECT from lib/sql.ts and returns its rows. */
export async function rows<T>(name: SqlName, params: Params = {}, runner: Runner = pool()): Promise<T[]> {
  try {
    const [result] = await runner.query(statement(name), clean(params));
    return result as T[];
  } catch (error) {
    throw explain(name, error);
  }
}

/** Runs an INSERT, UPDATE, DELETE or CALL from lib/sql.ts. */
export async function run(name: SqlName, params: Params = {}, runner: Runner = pool()) {
  try {
    const [result] = await runner.query(statement(name), clean(params));
    // A CALL returns a list of results; the last one holds the row counts.
    const header = (Array.isArray(result) ? result[result.length - 1] : result) as mysql.ResultSetHeader;
    return { insertId: header?.insertId ?? 0, affectedRows: header?.affectedRows ?? 0 };
  } catch (error) {
    throw explain(name, error);
  }
}

/** Runs several statements as one transaction: all are saved, or none are. */
export async function transaction<T>(work: (connection: mysql.PoolConnection) => Promise<T>): Promise<T> {
  const connection = await pool().getConnection();
  try {
    await connection.beginTransaction();
    const result = await work(connection);
    await connection.commit();
    return result;
  } catch (error) {
    await connection.rollback();
    throw error;
  } finally {
    connection.release();
  }
}
