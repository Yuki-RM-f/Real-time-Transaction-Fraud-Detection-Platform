const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api/v1';

export async function apiGet<T = any>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`);
  return unwrap<T>(response);
}

export async function apiPost<T = any>(path: string, body?: any): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  return unwrap<T>(response);
}

export async function apiPut<T = any>(path: string, body?: any): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body)
  });
  return unwrap<T>(response);
}

export async function apiDelete<T = any>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, { method: 'DELETE' });
  return unwrap<T>(response);
}

async function unwrap<T>(response: Response): Promise<T> {
  const payload = await response.json();
  if (!response.ok || payload.code !== 0) {
    throw new Error(payload.message || '请求失败');
  }
  return payload.data as T;
}
