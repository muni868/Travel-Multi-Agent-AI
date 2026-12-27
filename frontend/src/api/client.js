/**
 * api/client.js — Axios instance + WebSocket helper.
 *
 * All API calls go through this client so the base URL and auth header
 * are set in one place. The WebSocket helper connects to the backend's
 * live-update stream for a given trip.
 */

import axios from 'axios';

const BASE_URL = import.meta.env.VITE_API_BASE || '';

const api = axios.create({
  baseURL: BASE_URL,
  headers: { 'Content-Type': 'application/json' },
});

// Attach JWT token from localStorage to every request.
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token');
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// On 401, clear token and redirect to login with expired notice flag.
api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem('token');
      localStorage.removeItem('user');
      sessionStorage.setItem('session_expired', 'true');
      if (window.location.pathname !== '/login') {
        window.location.href = '/login';
      }
    }
    return Promise.reject(err);
  }
);

export default api;

/* ── Auth ────────────────────────────────────────────────────────────────────── */
export const authAPI = {
  signup: (data) => api.post('/auth/signup', data),
  login:  (data) => api.post('/auth/login', data),
  me:     ()     => api.get('/auth/me'),
};

/* ── Trips ───────────────────────────────────────────────────────────────────── */
export const tripsAPI = {
  create:             (data)                  => api.post('/trips/', data),
  list:               ()                      => api.get('/trips/'),
  get:                (id)                    => api.get(`/trips/${id}`),
  regenerate:         (id, section)           => api.post(`/trips/${id}/regenerate`, { section }),
  confirmFeasibility: (id, transport_preference) => api.post(`/trips/${id}/confirm_feasibility`, { transport_preference }),
  exportPdf:          (id)                    => api.get(`/trips/${id}/export-pdf`, { responseType: 'blob' }),
};

/* ── WebSocket ───────────────────────────────────────────────────────────────── */

export function openTripSocket(tripId, onMessage, onClose) {
  const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws';
  // Use window.location.host (e.g. localhost:5173 or localhost:8000) if VITE_WS_HOST not specified
  const host = import.meta.env.VITE_WS_HOST || window.location.host;
  const url = `${protocol}://${host}/trips/ws/${tripId}`;

  const ws = new WebSocket(url);

  ws.onopen = () => {
    console.log(`[WS] Opened connection to ${url}`);
  };

  ws.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data);
      onMessage(data);
    } catch (e) {
      console.warn('[WS] Failed to parse message:', event.data);
    }
  };

  ws.onerror = (err) => {
    console.warn('[WS] Connection error:', err);
  };

  ws.onclose = () => {
    console.log(`[WS] Connection closed for ${tripId}`);
    if (onClose) onClose();
  };

  return ws;
}
