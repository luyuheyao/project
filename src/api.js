import axios from 'axios';

export const api = axios.create({
  baseURL: 'http://127.0.0.1:3001/api',
  timeout: 10000
});

api.interceptors.response.use(
  (response) => response.data.data,
  (error) => {
    const message = error.response?.data?.message || error.message || '请求失败';
    return Promise.reject(new Error(message));
  }
);
