export interface User {
  id: string;
  email: string;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface DocumentItem {
  id: string;
  original_filename: string;
  content_type: string | null;
  status: string;
  error_message: string | null;
  page_count: number | null;
  chunk_count: number;
  created_at: string;
  updated_at: string;
}

export interface ChatSession {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface SourceSnippet {
  chunk_id: string;
  document_id: string;
  document_name: string;
  chunk_index: number;
  page_number: number | null;
  text: string;
  score: number;
}

export interface ChatMessage {
  id: string;
  session_id: string;
  role: 'user' | 'assistant';
  content: string;
  sources_json: SourceSnippet[] | null;
  created_at: string;
}

export interface ChatAnswerResponse {
  assistant_message: ChatMessage;
  sources: SourceSnippet[];
}

export interface ProviderSummary {
  llm_provider: string;
  llm_model: string;
  embedding_provider: string;
  embedding_model: string;
}
