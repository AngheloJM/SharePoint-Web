const BASE_URL = import.meta.env.VITE_API_URL || '';

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

let unauthorizedHandler = () => {};

/** Se llama una vez desde la app para reaccionar a una sesión expirada (ej. cerrar sesión). */
export function setUnauthorizedHandler(fn) {
  unauthorizedHandler = fn;
}

async function request(path, { method = 'GET', token, body, isFormData = false } = {}) {
  const headers = {};
  if (token) headers['Authorization'] = `Bearer ${token}`;
  if (body && !isFormData) headers['Content-Type'] = 'application/json';

  const response = await fetch(`${BASE_URL}${path}`, {
    method,
    headers,
    body: isFormData ? body : body !== undefined ? JSON.stringify(body) : undefined,
  });

  // Un 401 con token adjunto significa sesión expirada; sin token (ej. /login con
  // credenciales incorrectas) es un error normal que se maneja abajo.
  if (response.status === 401 && token) {
    unauthorizedHandler();
    throw new ApiError('Sesión expirada. Por favor ingresa de nuevo.', 401);
  }

  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new ApiError(data.detail || 'Error de conexión con el servidor', response.status);
  }

  if (response.status === 204) return null;
  return response.json();
}

/** Descarga un archivo (blob) autenticado; devuelve { blob, filename }. */
async function download(path, token, { method = 'GET', json } = {}) {
  const headers = token ? { Authorization: `Bearer ${token}` } : {};
  if (json !== undefined) headers['Content-Type'] = 'application/json';
  const response = await fetch(`${BASE_URL}${path}`, {
    method,
    headers,
    body: json !== undefined ? JSON.stringify(json) : undefined,
  });
  if (response.status === 401 && token) {
    unauthorizedHandler();
    throw new ApiError('Sesión expirada. Por favor ingresa de nuevo.', 401);
  }
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new ApiError(data.detail || 'Error de conexión con el servidor', response.status);
  }
  const disposition = response.headers.get('Content-Disposition') || '';
  const match = disposition.match(/filename="?([^"]+)"?/);
  return { blob: await response.blob(), filename: match ? match[1] : 'reporte.xlsx' };
}

export const api = {
  login(username, password) {
    const formData = new FormData();
    formData.append('username', username);
    formData.append('password', password);
    return request('/login', { method: 'POST', body: formData, isFormData: true });
  },

  getItems(token, { status, fromDate, toDate, forceRefresh } = {}) {
    const params = new URLSearchParams();
    if (status) params.set('status', status);
    if (fromDate) params.set('from_date', fromDate);
    if (toDate) params.set('to_date', toDate);
    if (forceRefresh) params.set('force_refresh', 'true');
    return request(`/items?${params.toString()}`, { token });
  },

  /** lista: 'l1' (Lista 1, varios campos) o 'l2' (Lista 2, solo Observaciones). */
  updateItem(token, id, fields, lista = 'l1') {
    return request(`/items/${encodeURIComponent(id)}?lista=${lista}`, {
      method: 'PATCH',
      token,
      body: { fields },
    });
  },

  /** modo: 'linea' (número de línea) | 'id' (ID de SharePoint) | 'auto' (ambos). */
  diagnostico(token, q, modo = 'auto') {
    const params = new URLSearchParams({ q, modo });
    return request(`/diagnostico?${params}`, { token });
  },

  cargaMasivaPreview(token, file) {
    const formData = new FormData();
    formData.append('file', file);
    return request('/carga-masiva/preview', { method: 'POST', token, body: formData, isFormData: true });
  },

  cargaMasivaAplicar(token, rows) {
    return request('/carga-masiva/aplicar', { method: 'POST', token, body: { rows } });
  },

  reporteMensual(token, anio, mes) {
    return download(`/reportes/mensual?anio=${anio}&mes=${mes}`, token);
  },
  dashboard(token) {
    return request('/dashboard', { token });
  },
  /** Excel con las filas filtradas de la tabla: { filas: [...], filtros: 'texto' }. */
  exportarGestiones(token, body) {
    return download('/exportar/gestiones', token, { method: 'POST', json: body });
  },
  /** desde/hasta en 'YYYY-MM-DD', ambos incluidos. */
  reporteRango(token, desde, hasta) {
    const q = new URLSearchParams({ desde, hasta });
    return download(`/reportes/rango?${q}`, token);
  },
};
