import { getPool, isMockMode } from './database.js';
import * as mock from './mockRepository.js';
import * as real from './sqlRepository.js';

async function useReal() {
  const pool = await getPool();
  return pool && !isMockMode();
}

async function pick() {
  return (await useReal()) ? real : mock;
}

export async function run(method, ...args) {
  const repository = await pick();
  if (!repository[method]) {
    throw new Error(`接口方法不存在：${method}`);
  }
  return repository[method](...args);
}

export async function currentMode() {
  await getPool();
  return isMockMode() ? 'mock' : 'sql';
}
