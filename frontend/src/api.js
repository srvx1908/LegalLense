// API client connecting the React frontend to the FastAPI LegalLens AI backend.
// For Lovable / production deployment, replace the fallback URL below with your deployed backend URL (e.g. https://legallens-api.onrender.com).
const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';
const TOKEN_KEY = 'legalLensJwtToken';

function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

function setToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

async function request(endpoint, options = {}) {
  const token = getToken();
  const headers = { ...options.headers };

  if (token && !headers['Authorization']) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  if (!(options.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }

  const response = await fetch(`${API_URL}${endpoint}`, {
    ...options,
    headers,
  });

  if (response.status === 204) {
    return null;
  }

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    const errorMsg = data.detail || (typeof data === 'string' ? data : 'An unexpected error occurred.');
    throw new Error(errorMsg);
  }

  return data;
}

export const auth = {
  async register({ name, email, password }) {
    const data = await request('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify({ name, email, password }),
    });
    setToken(data.access_token);
    return data;
  },

  async login({ email, password }) {
    const data = await request('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
    setToken(data.access_token);
    return data;
  },

  async me() {
    if (!getToken()) throw new Error('No active session');
    return request('/api/auth/me');
  },

  logout() {
    setToken(null);
  },
};

export const documents = {
  async list() {
    return request('/api/documents');
  },

  async get(id) {
    return request(`/api/documents/${id}`);
  },

  async validatePreview(file) {
    const body = new FormData();
    body.append('file', file);
    return request('/api/documents/validate-process', {
      method: 'POST',
      body,
    });
  },

  async upload(file) {
    const body = new FormData();
    body.append('file', file);
    return request('/api/documents', {
      method: 'POST',
      body,
    });
  },

  async delete(id) {
    return request(`/api/documents/${id}`, {
      method: 'DELETE',
    });
  },

  async askQuestion(id, question) {
    return request(`/api/documents/${id}/questions`, {
      method: 'POST',
      body: JSON.stringify({ question }),
    });
  },

  async getChatHistory(id) {
    return request(`/api/documents/${id}/chat`);
  },
};
