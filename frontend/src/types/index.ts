export type JobStatus = 'queued' | 'running' | 'succeeded' | 'failed'

export type JobEventType =
  | 'job_created'
  | 'stage_started'
  | 'stage_completed'
  | 'insight'
  | 'artifact_created'
  | 'job_succeeded'
  | 'job_failed'

export interface JobEvent {
  id: string
  job_id: string
  type: JobEventType
  stage: string
  message: string
  data: Record<string, unknown>
  created_at: string
}

export interface JobRecord {
  job_id: string
  prompt: string
  status: JobStatus
  created_at: string
  updated_at: string
  error?: string | null
  artifacts: string[]
}

export interface UploadItem {
  file_id: string
  filename: string
  path: string
}

export interface TitleCandidate {
  title: string
  style: string
  rationale: string
}

export interface NamingResult {
  titles: TitleCandidate[]
  content_source: string
}

// ── Chat types ──────────────────────────────────────────────────

export type ChatEventType =
  | 'intent_detected'
  | 'thinking'
  | 'stage_started'
  | 'stage_completed'
  | 'chat_message'
  | 'clip_result'
  | 'title_result'
  | 'done'
  | 'error'

export interface ChatEvent {
  id: string
  session_id: string
  type: ChatEventType
  message: string
  data: Record<string, unknown>
  created_at: string
}

export type MessageRole = 'user' | 'assistant'

export interface UIChatMessage {
  id: string
  role: MessageRole
  content: string
  attachedFileNames: string[]
  attachedFileIds: string[]
  events: ChatEvent[]
  status: 'idle' | 'thinking' | 'streaming' | 'done' | 'error'
}

