import type { JobRecord, NamingResult, UploadItem } from '../types'

export const API_BASE = import.meta.env.VITE_API_BASE ?? 'http://localhost:8100/api'

async function decodeJson<T>(response: Response, fallbackMessage: string): Promise<T> {
  if (!response.ok) {
    let detail = fallbackMessage
    try {
      const body = (await response.json()) as { detail?: string }
      detail = body.detail ?? detail
    } catch {
      // ignore
    }
    throw new Error(detail)
  }
  return response.json() as Promise<T>
}

export async function listJobs(): Promise<JobRecord[]> {
  const response = await fetch(`${API_BASE}/jobs`)
  return decodeJson(response, 'Failed to fetch jobs')
}

export async function createJob(payload: {
  prompt: string
  uploaded_file_ids: string[]
  desired_durations: number[]
  desired_clip_count: number
}): Promise<{ job_id: string; status: string }> {
  const response = await fetch(`${API_BASE}/jobs`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  return decodeJson(response, 'Failed to create job')
}

export async function listUploads(): Promise<UploadItem[]> {
  const response = await fetch(`${API_BASE}/uploads`)
  return decodeJson(response, 'Failed to fetch uploads')
}

export async function uploadFiles(files: File[]): Promise<UploadItem[]> {
  const formData = new FormData()
  files.forEach((file) => formData.append('files', file))
  const response = await fetch(`${API_BASE}/uploads`, { method: 'POST', body: formData })
  return decodeJson(response, 'Failed to upload files')
}

export const exportDownloadUrl = (jobId: string, filename: string) => `${API_BASE}/exports/${jobId}/download/${filename}`

export async function suggestTitles(payload: {
  prompt: string
  uploaded_file_ids: string[]
  count?: number
}): Promise<NamingResult> {
  const response = await fetch(`${API_BASE}/naming`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...payload, count: payload.count ?? 5 }),
  })
  return decodeJson(response, 'Failed to suggest titles')
}

export async function sendChatMessage(payload: {
  session_id: string | null
  message: string
  uploaded_file_ids: string[]
}): Promise<Response> {
  const response = await fetch(`${API_BASE}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!response.ok || !response.body) {
    const body = await response.json().catch(() => ({})) as { detail?: string }
    throw new Error(body.detail ?? 'Chat request failed')
  }
  return response
}
