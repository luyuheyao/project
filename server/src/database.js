import dotenv from 'dotenv';
import tediousSql from 'mssql';
import nodeSql from 'mssql/msnodesqlv8.js';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
dotenv.config({ path: path.resolve(__dirname, '..', '.env') });

const mode = process.env.DB_MODE || 'auto';
const driver = process.env.DB_DRIVER || 'tedious';
const sql = driver === 'msnodesqlv8' ? nodeSql : tediousSql;
let poolPromise = null;
let usingMock = mode === 'mock';

const serverName = process.env.DB_INSTANCE
  ? `${process.env.DB_SERVER || 'localhost'}\\${process.env.DB_INSTANCE}`
  : process.env.DB_SERVER || 'localhost';

const config =
  driver === 'msnodesqlv8'
    ? {
        driver: 'msnodesqlv8',
        connectionString:
          process.env.DB_CONNECTION_STRING ||
          `Driver={ODBC Driver 18 for SQL Server};Server=${serverName};Database=${process.env.DB_DATABASE || 'BikeSharingDB'};Trusted_Connection=yes;TrustServerCertificate=yes;`
      }
    : {
        server: process.env.DB_SERVER || 'localhost',
        port: process.env.DB_PORT ? Number(process.env.DB_PORT) : 1433,
        database: process.env.DB_DATABASE || 'BikeSharingDB',
        user: process.env.DB_USER || 'sa',
        password: process.env.DB_PASSWORD || '',
        options: {
          encrypt: process.env.DB_ENCRYPT === 'true',
          trustServerCertificate: process.env.DB_TRUST_SERVER_CERTIFICATE !== 'false'
        }
      };

export async function getPool() {
  if (usingMock) {
    return null;
  }

  if (!poolPromise) {
    poolPromise = sql.connect(config).catch((error) => {
      poolPromise = null;
      if (mode === 'sql') {
        throw error;
      }
      usingMock = true;
      console.warn(`[api] SQL Server unavailable, switched to mock data: ${error.message}`);
      return null;
    });
  }

  return poolPromise;
}

export function isMockMode() {
  return usingMock;
}

export { sql };
