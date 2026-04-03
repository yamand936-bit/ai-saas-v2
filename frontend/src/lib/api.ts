import axios from 'axios';
import { useAuthStore } from '../store/auth';

const api = axios.create({
  baseURL: 'http://localhost:8000/api/v1',
  headers: {
    'Content-Type': 'application/json',
  },
});

api.interceptors.request.use((config) => {
  const token = useAuthStore.getState().token;
  const apiKey = useAuthStore.getState().apiKey;

  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  if (apiKey) {
    config.headers['X-API-Key'] = apiKey;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true;
      try {
        const refreshToken = useAuthStore.getState().refreshToken;
        if (!refreshToken) throw new Error("No refresh token");

        const res = await axios.post('http://localhost:8000/api/v1/auth/refresh', {
          refresh_token: refreshToken
        });
        
        useAuthStore.getState().setAuth(res.data.access_token, res.data.refresh_token);
        
        originalRequest.headers.Authorization = `Bearer ${res.data.access_token}`;
        return api(originalRequest);
      } catch (e) {
        useAuthStore.getState().logout();
        if (typeof window !== "undefined") {
           window.location.href = '/en/auth'; // Quick redirect
        }
      }
    }
    return Promise.reject(error);
  }
);

export default api;
