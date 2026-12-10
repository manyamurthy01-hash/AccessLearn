
import type {
  GeminiTestResponse,
  HealthResponse,
  ImageDescriptionItem,
  JobRecord,
  SettingsResponse,
  ChatConversation,
  ChatConversationDetail,
  SendChatMessageResponse,
} from './types';

// Use deployed backend URL in production.
// If unset, relative URLs continue to work for local development.
const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ?? ''
).replace(/\/+$/, '');

function apiUrl(path: string): string {
  return `${API_BASE_URL}${path}`;
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) {
        message =
          typeof data.detail === 'string'
            ? data.detail
            : JSON.stringify(data.detail);
      }
    } catch {
      const text = await res.text().catch(() => '');
      if (text) message = text;
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export async function fetchHealth(): Promise<HealthResponse> {
  const res = await fetch(apiUrl('/api/health'));
  return handleResponse<HealthResponse>(res);
}

export async function fetchSettings(): Promise<SettingsResponse> {
  const res = await fetch(apiUrl('/api/settings'));
  return handleResponse<SettingsResponse>(res);
}

export async function updateSettings(payload: {
  gemini_model?: string;
  gemini_api_key?: string;
}): Promise<{
  saved: boolean;
  gemini_configured: boolean;
  gemini_key_preview: string | null;
  gemini_model: string;
}> {
  const res = await fetch(apiUrl('/api/settings'), {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return handleResponse(res);
}

export async function testGeminiConnection(): Promise<GeminiTestResponse> {
  const res = await fetch(apiUrl('/api/settings/test-gemini'), {
    method: 'POST',
  });
  return handleResponse<GeminiTestResponse>(res);
}

export async function fetchJobs(): Promise<JobRecord[]> {
  const res = await fetch(apiUrl('/api/jobs'));
  return handleResponse<JobRecord[]>(res);
}

export async function fetchJob(jobId: string): Promise<JobRecord> {
  const res = await fetch(
    apiUrl(`/api/jobs/${encodeURIComponent(jobId)}`)
  );
  return handleResponse<JobRecord>(res);
}

export async function uploadMaterial(
  file: File,
  autoProcess = true
): Promise<JobRecord> {
  const formData = new FormData();
  formData.append('file', file);

  const res = await fetch(
    apiUrl(
      `/api/materials/upload?auto_process=${autoProcess ? 'true' : 'false'}`
    ),
    {
      method: 'POST',
      body: formData,
    }
  );

  return handleResponse<JobRecord>(res);
}

export async function processJob(
  jobId: string,
  forceAll = false
): Promise<JobRecord> {
  const res = await fetch(
    apiUrl(
      `/api/jobs/${encodeURIComponent(jobId)}/process?force_all=${forceAll ? 'true' : 'false'}`
    ),
    { method: 'POST' }
  );
  return handleResponse<JobRecord>(res);
}

export async function updateJobApproval(
  jobId: string,
  approvalStatus: 'pending' | 'approved' | 'needs_revision',
  approvedBy = 'University Reviewer'
): Promise<JobRecord> {
  const res = await fetch(
    apiUrl(`/api/jobs/${encodeURIComponent(jobId)}/approval`),
    {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        approval_status: approvalStatus,
        approved_by: approvedBy,
      }),
    }
  );
  return handleResponse<JobRecord>(res);
}

export async function saveJobResults(
  jobId: string,
  payload: {
    summary?: string;
    simplified_notes?: string;
    dyslexia_friendly_text?: string;
    audio_script?: string;
    image_descriptions?: ImageDescriptionItem[];
  }
): Promise<JobRecord> {
  const res = await fetch(
    apiUrl(`/api/jobs/${encodeURIComponent(jobId)}/results`),
    {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }
  );
  return handleResponse<JobRecord>(res);
}

export async function deleteJob(
  jobId: string
): Promise<{ deleted: boolean; id: string }> {
  const res = await fetch(
    apiUrl(`/api/jobs/${encodeURIComponent(jobId)}`),
    { method: 'DELETE' }
  );
  return handleResponse(res);
}

export function getDownloadUrl(jobId: string, section: string): string {
  return apiUrl(
    `/api/jobs/${encodeURIComponent(jobId)}/download?section=${encodeURIComponent(section)}`
  );
}

export async function fetchChatConversations(): Promise<{
  conversations: ChatConversation[];
}> {
  const res = await fetch(apiUrl('/api/chat/conversations'));
  return handleResponse(res);
}

export async function createChatConversation(): Promise<ChatConversation> {
  const res = await fetch(apiUrl('/api/chat/conversations'), {
    method: 'POST',
  });
  return handleResponse(res);
}

export async function fetchChatConversation(
  id: string
): Promise<ChatConversationDetail> {
  const res = await fetch(
    apiUrl(`/api/chat/conversations/${encodeURIComponent(id)}`)
  );
  return handleResponse(res);
}

export async function sendChatMessage(
  id: string,
  content: string
): Promise<SendChatMessageResponse> {
  const res = await fetch(
    apiUrl(`/api/chat/conversations/${encodeURIComponent(id)}/messages`),
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ content }),
    }
  );
  return handleResponse(res);
}

export async function renameChatConversation(
  id: string,
  title: string
): Promise<ChatConversation> {
  const res = await fetch(
    apiUrl(`/api/chat/conversations/${encodeURIComponent(id)}`),
    {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title }),
    }
  );
  return handleResponse(res);
}

export async function deleteChatConversation(
  id: string
): Promise<{ success: boolean; message: string }> {
  const res = await fetch(
    apiUrl(`/api/chat/conversations/${encodeURIComponent(id)}`),
    { method: 'DELETE' }
  );
  return handleResponse(res);
}

export async function sendChatImageMessage(
  id: string,
  content: string,
  image: File
): Promise<SendChatMessageResponse> {
  const formData = new FormData();
  formData.append('image', image);
  formData.append('content', content);

  const res = await fetch(
    apiUrl(`/api/chat/conversations/${encodeURIComponent(id)}/image`),
    {
      method: 'POST',
      body: formData,
    }
  );

  return handleResponse(res);
}
