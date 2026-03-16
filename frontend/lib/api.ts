import type {
  AuthResponse,
  ChatAnswerResponse,
  ChatMessage,
  ChatSession,
  DocumentItem,
  ProviderSummary,
  User,
} from '@/lib/types';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || 'http://localhost:8000/api';

async function request<T>(path: string, options: RequestInit = {}, token?: string | null): Promise<T> {
  const headers = new Headers(options.headers);
  if (!headers.has('Content-Type') && !(options.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json');
  }
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers,
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : 'Network request failed';
    throw new Error(message || 'Network request failed');
  }

  if (!response.ok) {
    const text = await response.text();
    let detail = text;
    try {
      const json = JSON.parse(text);
      detail = json.detail || JSON.stringify(json);
    } catch {
      // keep raw text
    }
    throw new Error(detail || 'Request failed');
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json();
}

export const api = {
  register(email: string, password: string) {
    return request<AuthResponse>('/auth/register', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
  },

  login(email: string, password: string) {
    return request<AuthResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
  },

  me(token: string) {
    return request<User>('/auth/me', {}, token);
  },

  providers(token: string) {
    return request<ProviderSummary>('/system/providers', {}, token);
  },

  documents(token: string) {
    return request<DocumentItem[]>('/documents', {}, token);
  },

  uploadDocument(file: File, token: string) {
    const form = new FormData();
    form.append('file', file);
    return request<DocumentItem>(
      '/documents/upload',
      {
        method: 'POST',
        body: form,
      },
      token,
    );
  },

  importUrl(url: string, title: string | null, token: string) {
    return request<DocumentItem>(
      '/documents/from-url',
      {
        method: 'POST',
        body: JSON.stringify({ url, title }),
      },
      token,
    );
  },

  deleteDocument(documentId: string, token: string) {
    return request<{ status: string }>(`/documents/${documentId}`, { method: 'DELETE' }, token);
  },

  reindex(token: string) {
    return request<{ indexed_chunks: number; provider: string; model: string }>(
      '/documents/reindex',
      {
        method: 'POST',
      },
      token,
    );
  },

  sessions(token: string) {
    return request<ChatSession[]>('/chat/sessions', {}, token);
  },

  createSession(token: string, title = 'New chat') {
    return request<ChatSession>(
      '/chat/sessions',
      {
        method: 'POST',
        body: JSON.stringify({ title }),
      },
      token,
    );
  },

  deleteSession(sessionId: string, token: string) {
    return request<{ status: string }>(`/chat/sessions/${sessionId}`, { method: 'DELETE' }, token);
  },

  sessionMessages(sessionId: string, token: string) {
    return request<ChatMessage[]>(`/chat/sessions/${sessionId}/messages`, {}, token);
  },

  sendMessage(sessionId: string, content: string, documentIds: string[] | null, token: string) {
    return request<ChatAnswerResponse>(
      `/chat/sessions/${sessionId}/messages`,
      {
        method: 'POST',
        body: JSON.stringify({ content, document_ids: documentIds }),
      },
      token,
    );
  },
};
