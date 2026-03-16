'use client';

import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from 'react';
import { useRouter } from 'next/navigation';

import { api } from '@/lib/api';
import { clearAuth, getStoredUser, getToken } from '@/lib/auth';
import type {
  ChatAnswerResponse,
  ChatMessage,
  ChatSession,
  DocumentItem,
  ProviderSummary,
  SourceSnippet,
  User,
} from '@/lib/types';

function formatDate(value: string) {
  return new Date(value).toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  });
}

function sessionTitle(session: ChatSession) {
  return session.title?.trim() || 'New chat';
}

function sourceScore(score: number) {
  return `${Math.round(score * 100)}% match`;
}

export function DashboardClient() {
  const router = useRouter();
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [providers, setProviders] = useState<ProviderSummary | null>(null);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [selectedSessionId, setSelectedSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [selectedDocumentIds, setSelectedDocumentIds] = useState<string[]>([]);
  const [question, setQuestion] = useState('');
  const [urlInput, setUrlInput] = useState('');
  const [urlTitle, setUrlTitle] = useState('');
  const [loading, setLoading] = useState(true);
  const [chatLoading, setChatLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [importingUrl, setImportingUrl] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const messagesRef = useRef<HTMLDivElement | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  const latestSources = useMemo<SourceSnippet[]>(() => {
    const latestAssistant = [...messages].reverse().find((message) => message.role === 'assistant');
    return (latestAssistant?.sources_json ?? []) as SourceSnippet[];
  }, [messages]);

  const readyDocuments = useMemo(() => documents.filter((doc) => doc.status === 'ready'), [documents]);

  useEffect(() => {
    const storedToken = getToken();
    const storedUser = getStoredUser();
    if (!storedToken) {
      router.replace('/login');
      return;
    }
    setToken(storedToken);
    setUser(storedUser);
  }, [router]);

  useEffect(() => {
    if (!token) return;
    void bootstrap(token);
  }, [token]);

  useEffect(() => {
    const node = messagesRef.current;
    if (!node) return;
    node.scrollTo({ top: node.scrollHeight, behavior: 'smooth' });
  }, [messages, chatLoading]);

  useEffect(() => {
    const textarea = textareaRef.current;
    if (!textarea) return;
    textarea.style.height = '0px';
    const nextHeight = Math.min(Math.max(textarea.scrollHeight, 52), 180);
    textarea.style.height = `${nextHeight}px`;
    textarea.style.overflowY = textarea.scrollHeight > 180 ? 'auto' : 'hidden';
  }, [question]);

  async function bootstrap(authToken: string) {
    setLoading(true);
    setError(null);
    try {
      const [me, providerInfo, docs, sessionList] = await Promise.all([
        api.me(authToken),
        api.providers(authToken),
        api.documents(authToken),
        api.sessions(authToken),
      ]);

      setUser(me);
      setProviders(providerInfo);
      setDocuments(docs);
      setSelectedDocumentIds(docs.filter((doc) => doc.status === 'ready').map((doc) => doc.id));
      setSessions(sessionList);

      if (sessionList.length > 0) {
        const first = sessionList[0].id;
        setSelectedSessionId(first);
        setMessages(await api.sessionMessages(first, authToken));
      } else {
        setSelectedSessionId(null);
        setMessages([]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load dashboard');
    } finally {
      setLoading(false);
    }
  }

  async function refreshDocuments(authToken: string, deletedId?: string) {
    const docs = await api.documents(authToken);
    setDocuments(docs);
    const readyIds = docs.filter((doc) => doc.status === 'ready').map((doc) => doc.id);
    setSelectedDocumentIds((current) => {
      const filtered = current.filter((id) => id !== deletedId && readyIds.includes(id));
      return filtered.length > 0 || readyIds.length === 0 ? filtered : readyIds;
    });
  }

  async function refreshSessions(authToken: string, preferredSessionId?: string | null) {
    const nextSessions = await api.sessions(authToken);
    setSessions(nextSessions);

    const nextId = preferredSessionId && nextSessions.some((session) => session.id === preferredSessionId)
      ? preferredSessionId
      : nextSessions[0]?.id ?? null;

    setSelectedSessionId(nextId);
    if (nextId) {
      setMessages(await api.sessionMessages(nextId, authToken));
    } else {
      setMessages([]);
    }
  }

  async function loadSession(sessionId: string) {
    if (!token || selectedSessionId === sessionId || chatLoading) return;
    setError(null);
    setSelectedSessionId(sessionId);
    try {
      setMessages(await api.sessionMessages(sessionId, token));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load session');
    }
  }

  async function createSession() {
    if (!token) return;
    setError(null);
    try {
      const created = await api.createSession(token);
      setSessions((current) => [created, ...current]);
      setSelectedSessionId(created.id);
      setMessages([]);
      setQuestion('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create chat');
    }
  }

  async function deleteSession(sessionId: string) {
    if (!token) return;
    if (!window.confirm('Delete this chat?')) return;

    setError(null);
    try {
      await api.deleteSession(sessionId, token);
      const preferred = selectedSessionId === sessionId ? null : selectedSessionId;
      await refreshSessions(token, preferred);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete chat');
    }
  }

  async function uploadFile(file: File) {
    if (!token) return;
    setUploading(true);
    setError(null);
    setStatusMessage(null);
    try {
      await api.uploadDocument(file, token);
      await refreshDocuments(token);
      setStatusMessage('Document uploaded successfully.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed');
    } finally {
      setUploading(false);
    }
  }

  async function importUrl() {
    if (!token || !urlInput.trim()) return;
    setImportingUrl(true);
    setError(null);
    setStatusMessage(null);
    try {
      await api.importUrl(urlInput.trim(), urlTitle.trim() || null, token);
      setUrlInput('');
      setUrlTitle('');
      await refreshDocuments(token);
      setStatusMessage('URL added to knowledge base.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'URL import failed');
    } finally {
      setImportingUrl(false);
    }
  }

  async function deleteDocument(documentId: string) {
    if (!token) return;
    if (!window.confirm('Delete this document?')) return;
    setError(null);
    setStatusMessage(null);
    try {
      await api.deleteDocument(documentId, token);
      await refreshDocuments(token, documentId);
      setStatusMessage('Document deleted.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete document');
    }
  }

  async function reindexDocuments() {
    if (!token) return;
    setError(null);
    setStatusMessage(null);
    try {
      const result = await api.reindex(token);
      setStatusMessage(`Reindexed ${result.indexed_chunks} chunks using ${result.provider}/${result.model}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Reindex failed');
    }
  }

  async function handleAsk() {
    if (!token || !question.trim() || chatLoading) return;

    let sessionId = selectedSessionId;
    let createdSession: ChatSession | null = null;
    const outgoing = question.trim();

    const optimisticUser: ChatMessage = {
      id: `temp-user-${Date.now()}`,
      session_id: sessionId ?? 'pending',
      role: 'user',
      content: outgoing,
      sources_json: null,
      created_at: new Date().toISOString(),
    };

    setError(null);
    setStatusMessage(null);

    try {
      if (!sessionId) {
        createdSession = await api.createSession(token);
        sessionId = createdSession.id;
        optimisticUser.session_id = sessionId;
        setSelectedSessionId(sessionId);
        setSessions((current) => [createdSession as ChatSession, ...current]);
      }

      setMessages((current) => [...current, optimisticUser]);
      setQuestion('');
      setChatLoading(true);

      const result: ChatAnswerResponse = await api.sendMessage(sessionId as string, outgoing, selectedDocumentIds, token);
      const assistant = result.assistant_message;

      setMessages((current) => [
        ...current.filter((message) => message.id !== optimisticUser.id),
        { ...optimisticUser, id: `user-${Date.now()}` },
        assistant,
      ]);

      const now = new Date().toISOString();
      setSessions((current) => {
        const next = [...current];
        const index = next.findIndex((session) => session.id === sessionId);
        const title =
          createdSession?.title === 'New chat' || next[index]?.title === 'New chat'
            ? outgoing.slice(0, 60)
            : next[index]?.title ?? outgoing.slice(0, 60);

        if (index >= 0) {
          next[index] = { ...next[index], title, updated_at: now };
        } else {
          next.unshift({
            id: sessionId as string,
            title: outgoing.slice(0, 60),
            created_at: now,
            updated_at: now,
          });
        }

        next.sort((a, b) => +new Date(b.updated_at) - +new Date(a.updated_at));
        return next;
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to send message');
      if (sessionId) {
        try {
          setMessages(await api.sessionMessages(sessionId, token));
        } catch {
          setMessages((current) => current.filter((message) => message.id !== optimisticUser.id));
        }
      }
    } finally {
      setChatLoading(false);
    }
  }

  function toggleDocument(documentId: string) {
    setSelectedDocumentIds((current) =>
      current.includes(documentId) ? current.filter((id) => id !== documentId) : [...current, documentId],
    );
  }

  function handleComposerKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      void handleAsk();
    }
  }

  function logout() {
    clearAuth();
    router.replace('/login');
  }

  if (loading) {
    return <div className="chatgpt-loader">Loading workspace…</div>;
  }

  return (
    <main className="gpt-app-shell">
      <aside className="gpt-sidebar">
        <div className="gpt-sidebar-top">
          <button type="button" className="gpt-new-chat" onClick={createSession}>
            + New chat
          </button>
        </div>

        <div className="gpt-sidebar-scroll gpt-scrollbar">
          <div className="gpt-sidebar-group">
            <div className="gpt-sidebar-group-title">Chats</div>
            {sessions.length === 0 ? <p className="gpt-muted">No chats yet.</p> : null}
            {sessions.map((session) => (
              <div
                key={session.id}
                className={`gpt-chat-item ${selectedSessionId === session.id ? 'active' : ''}`}
                onClick={() => loadSession(session.id)}
                onKeyDown={(event) => {
                  if (event.key === 'Enter' || event.key === ' ') {
                    event.preventDefault();
                    void loadSession(session.id);
                  }
                }}
                role="button"
                tabIndex={0}
              >
                <div className="gpt-chat-item-main">
                  <div className="gpt-chat-title">{sessionTitle(session)}</div>
                  <div className="gpt-chat-date">{formatDate(session.updated_at)}</div>
                </div>
                <button
                  type="button"
                  className="gpt-icon-button"
                  aria-label="Delete chat"
                  onClick={(event) => {
                    event.stopPropagation();
                    void deleteSession(session.id);
                  }}
                >
                  ×
                </button>
              </div>
            ))}
          </div>
        </div>

        <div className="gpt-sidebar-bottom">
          <div className="gpt-user-block">
            <div className="gpt-user-email">{user?.email}</div>
            <div className="gpt-user-subtle">{providers?.llm_provider} · {providers?.llm_model}</div>
          </div>
          <button type="button" className="gpt-logout" onClick={logout}>
            Logout
          </button>
        </div>
      </aside>

      <section className="gpt-main">
        <header className="gpt-main-header">
          <div>
            <div className="gpt-page-title">AI Document Knowledge Assistant</div>
            <div className="gpt-page-subtitle">Ask grounded questions across your documents and URLs.</div>
          </div>
        </header>

        {error ? <div className="gpt-banner error">{error}</div> : null}
        {statusMessage ? <div className="gpt-banner success">{statusMessage}</div> : null}

        <div className="gpt-chat-layout">
          <div className="gpt-messages gpt-scrollbar" ref={messagesRef}>
            {messages.length === 0 && !chatLoading ? (
              <div className="gpt-empty-state">
                <h2>Start a conversation</h2>
                <p>Upload a document or paste a URL, then ask a question about it.</p>
                <div className="gpt-suggestion-row">
                  <button type="button" className="gpt-suggestion" onClick={() => setQuestion('What is the vacation policy?')}>
                    What is the vacation policy?
                  </button>
                  <button
                    type="button"
                    className="gpt-suggestion"
                    onClick={() => setQuestion('Summarize the key points from these documents.')}
                  >
                    Summarize the key points.
                  </button>
                </div>
              </div>
            ) : null}

            <div className="gpt-message-list">
              {messages.map((message) => (
                <div key={message.id} className={`gpt-message-row ${message.role}`}>
                  <div className="gpt-avatar">{message.role === 'user' ? 'Y' : 'AI'}</div>
                  <div className="gpt-message-card">
                    <div className="gpt-message-meta">
                      <strong>{message.role === 'user' ? 'You' : 'Assistant'}</strong>
                      <span>{formatDate(message.created_at)}</span>
                    </div>
                    <div className="gpt-message-text">{message.content}</div>
                    {message.role === 'assistant' && (message.sources_json?.length ?? 0) > 0 ? (
                      <div className="gpt-inline-sources">
                        {(message.sources_json ?? []).map((source) => (
                          <span className="gpt-source-chip" key={`${message.id}-${source.chunk_id}`}>
                            {source.document_name}
                            {source.page_number ? ` · p.${source.page_number}` : ''}
                          </span>
                        ))}
                      </div>
                    ) : null}
                  </div>
                </div>
              ))}

              {chatLoading ? (
                <div className="gpt-message-row assistant">
                  <div className="gpt-avatar">AI</div>
                  <div className="gpt-message-card">
                    <div className="gpt-message-meta">
                      <strong>Assistant</strong>
                      <span>Thinking…</span>
                    </div>
                    <div className="gpt-thinking">
                      <span />
                      <span />
                      <span />
                    </div>
                  </div>
                </div>
              ) : null}
            </div>
          </div>

          <div className="gpt-composer-wrap">
            <div className="gpt-composer-meta">
              <span>Active docs: {selectedDocumentIds.length}</span>
              <span>Enter to send · Shift+Enter for newline</span>
            </div>
            <div className="gpt-composer">
              <textarea
                ref={textareaRef}
                value={question}
                onChange={(event) => setQuestion(event.target.value)}
                onKeyDown={handleComposerKeyDown}
                placeholder="Message Doc Chat"
                rows={1}
              />
              <button type="button" className="gpt-send" onClick={handleAsk} disabled={chatLoading || !question.trim()}>
                {chatLoading ? '…' : '↑'}
              </button>
            </div>
          </div>
        </div>
      </section>

      <aside className="gpt-knowledge">
        <div className="gpt-knowledge-header">
          <div>
            <div className="gpt-knowledge-title">Knowledge</div>
            <div className="gpt-knowledge-subtitle">{readyDocuments.length} ready sources</div>
          </div>
          <button type="button" className="gpt-small-btn" onClick={reindexDocuments}>
            Reindex
          </button>
        </div>

        <div className="gpt-knowledge-scroll gpt-scrollbar">
          <section className="gpt-panel-card">
            <div className="gpt-panel-title-row">
              <h3>Add URL</h3>
              <button type="button" className="gpt-small-btn" onClick={importUrl} disabled={importingUrl || !urlInput.trim()}>
                {importingUrl ? 'Importing…' : 'Import'}
              </button>
            </div>
            <div className="gpt-field-stack">
              <input
                type="url"
                value={urlInput}
                onChange={(event) => setUrlInput(event.target.value)}
                placeholder="https://example.com/article"
              />
              <input
                type="text"
                value={urlTitle}
                onChange={(event) => setUrlTitle(event.target.value)}
                placeholder="Optional title"
              />
            </div>
          </section>

          <section className="gpt-panel-card">
            <div className="gpt-panel-title-row">
              <h3>Upload</h3>
            </div>
            <label className="gpt-upload-box">
              <input
                type="file"
                accept=".pdf,.docx"
                onChange={(event) => {
                  const file = event.target.files?.[0];
                  if (file) {
                    void uploadFile(file);
                    event.currentTarget.value = '';
                  }
                }}
              />
              <span>{uploading ? 'Uploading…' : 'Choose PDF or DOCX'}</span>
            </label>
          </section>

          <section className="gpt-panel-card">
            <div className="gpt-panel-title-row">
              <h3>Documents</h3>
              <span className="gpt-count-pill">{documents.length}</span>
            </div>
            {documents.length === 0 ? <p className="gpt-muted">No documents uploaded yet.</p> : null}
            <div className="gpt-doc-list">
              {documents.map((document) => (
                <label className="gpt-doc-item" key={document.id}>
                  <div className="gpt-doc-main">
                    <input
                      type="checkbox"
                      checked={selectedDocumentIds.includes(document.id)}
                      disabled={document.status !== 'ready'}
                      onChange={() => toggleDocument(document.id)}
                    />
                    <div className="gpt-doc-copy">
                      <strong>{document.original_filename}</strong>
                      <span>{formatDate(document.created_at)}</span>
                    </div>
                  </div>
                  <button
                    type="button"
                    className="gpt-icon-button"
                    aria-label="Delete document"
                    onClick={(event) => {
                      event.preventDefault();
                      event.stopPropagation();
                      void deleteDocument(document.id);
                    }}
                  >
                    ×
                  </button>
                  <div className="gpt-doc-tags">
                    <span className={`gpt-tag ${document.status}`}>{document.status}</span>
                    <span className="gpt-tag">{document.chunk_count} chunks</span>
                    {document.page_count ? <span className="gpt-tag">{document.page_count} pages</span> : null}
                  </div>
                  {document.error_message ? <div className="gpt-inline-error">{document.error_message}</div> : null}
                </label>
              ))}
            </div>
          </section>

          <section className="gpt-panel-card">
            <div className="gpt-panel-title-row">
              <h3>Latest sources</h3>
            </div>
            {latestSources.length === 0 ? <p className="gpt-muted">Answer sources will appear here.</p> : null}
            <div className="gpt-source-list">
              {latestSources.map((source) => (
                <article className="gpt-source-item" key={source.chunk_id}>
                  <div className="gpt-source-top">
                    <div>
                      <strong>{source.document_name}</strong>
                      <p>
                        Chunk {source.chunk_index}
                        {source.page_number ? ` · page ${source.page_number}` : ''}
                      </p>
                    </div>
                    <span className="gpt-tag">{sourceScore(source.score)}</span>
                  </div>
                  <p>{source.text}</p>
                </article>
              ))}
            </div>
          </section>
        </div>
      </aside>
    </main>
  );
}
