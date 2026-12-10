export type NavTab =
  | 'dashboard'
  | 'upload'
  | 'workspace'
  | 'chat'
  | 'files'
  | 'results'
  | 'settings'
  | 'help';

export type AgentStatusValue =
  | 'idle'
  | 'queued'
  | 'running'
  | 'completed'
  | 'failed'
  | 'skipped';

export type JobStatusValue = 'uploaded' | 'processing' | 'completed' | 'failed';

export interface AgentState {
  id: string;
  name: string;
  role: string;
  status: AgentStatusValue;
  detail: string;
  started_at: string | null;
  completed_at: string | null;
  duration_ms: number | null;
  error: string | null;
}

export interface ImageDescriptionItem {
  image_id: string;
  filename: string;
  location: string;
  url: string;
  alt_text: string;
  detailed_description: string;
  status: 'pending' | 'described' | 'error' | 'skipped';
  error: string | null;
}

export interface VerificationCheck {
  name: string;
  passed: boolean;
  message: string;
}

export interface VerificationReport {
  overall_status: 'passed' | 'warnings' | 'incomplete';
  score: number;
  checks: VerificationCheck[];
  recommendations: string[];
  summary: string;
  approval_status: 'pending' | 'approved' | 'needs_revision';
  approved_by: string | null;
  approved_at: string | null;
}

export interface DocumentStats {
  pages_or_slides: number;
  unit_label: string;
  word_count: number;
  char_count: number;
  image_count: number;
}

export interface ConversionResults {
  extracted_text: string;
  summary: string;
  simplified_notes: string;
  dyslexia_friendly_text: string;
  image_descriptions: ImageDescriptionItem[];
  accessibility_recommendations: string[];
  audio_script: string;
  audio_url: string | null;
  audio_filename: string | null;
  audio_status: 'not_started' | 'ready' | 'error';
  audio_error: string | null;
  output_dir: string | null;
  verification: VerificationReport | null;
  edited_at: string | null;
}

export interface LogEntry {
  timestamp: string;
  agent: string;
  level: 'info' | 'warning' | 'error';
  message: string;
}

export interface JobRecord {
  id: string;
  filename: string;
  file_type: string;
  file_size_bytes: number;
  uploaded_at: string;
  status: JobStatusValue;
  current_stage: string;
  error: string | null;
  document_stats: DocumentStats;
  agents: AgentState[];
  results: ConversionResults;
  logs: LogEntry[];
}

export interface HealthResponse {
  status: string;
  service: string;
  database_connected: boolean;
  database_error: string | null;
  database_preview: string;
  gemini_configured: boolean;
  gemini_key_preview: string | null;
  gemini_model: string;
  supported_formats: string[];
  agents_count: number;
}

export interface SettingsResponse {
  database_connected: boolean;
  database_error: string | null;
  database_preview: string;
  gemini_configured: boolean;
  gemini_key_preview: string | null;
  gemini_model: string;
  available_models: string[];
}

export interface GeminiTestResponse {
  ok: boolean;
  model: string;
  available_models?: string[];
  latency_ms: number | null;
  response_text: string | null;
  error: string | null;
}

export interface ChatConversation {
  id: string;
  title: string;
  is_title_custom: boolean;
  created_at: string;
  updated_at: string;
}

export interface ChatMessage {
  id: number;
  role: 'user' | 'assistant';
  content: string;
  mode: string;
  created_at: string;
}

export interface ChatConversationDetail {
  conversation: ChatConversation;
  messages: ChatMessage[];
}

export interface SendChatMessageResponse {
  user_message: ChatMessage;
  assistant_message: ChatMessage;
  conversation: ChatConversation;
}
