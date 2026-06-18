import { useEffect, useMemo, useState } from 'react'
import type { ChangeEvent } from 'react'
import { ResultPanel } from '../components/ResultPanel'
import { useJobEvents } from '../hooks/useJobEvents'
import { createJob, listJobs, listUploads, suggestTitles, uploadFiles } from '../services/api'
import type { JobEvent, JobRecord, NamingResult, UploadItem } from '../types'

const PLACEHOLDER = '告诉 AI 你想做什么，例如：\n· 给视频起一个标题\n· 挑出 3 个高光片段\n· 总结视频内容\n· 生成字幕和封面文案'

const NAMING_KEYWORDS = ['标题', '命名', '起名', '取名', 'title', '名字', '名称']
function isNamingIntent(text: string): boolean {
  return NAMING_KEYWORDS.some((kw) => text.includes(kw))
}

export function ClipPilotPage() {
  const [prompt, setPrompt] = useState('')
  const [selectedFileIds, setSelectedFileIds] = useState<string[]>([])
  const [uploads, setUploads] = useState<UploadItem[]>([])
  const [jobs, setJobs] = useState<JobRecord[]>([])
  const [activeJobId, setActiveJobId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [namingResult, setNamingResult] = useState<NamingResult | null>(null)
  const [namingLoading, setNamingLoading] = useState(false)

  const { events, status, latestTerminalEvent } = useJobEvents(activeJobId)

  useEffect(() => {
    void refreshData()
  }, [])

  useEffect(() => {
    if (latestTerminalEvent) {
      void refreshData()
    }
  }, [latestTerminalEvent])

  const mergedPayload = useMemo(() => mergePayloads(events), [events])
  const exportPayload = useMemo(
    () => (latestTerminalEvent?.type === 'job_succeeded' ? (latestTerminalEvent.data as Record<string, unknown>) : null),
    [latestTerminalEvent],
  )
  const runState: 'idle' | 'running' | 'succeeded' | 'failed' =
    latestTerminalEvent?.type === 'job_failed' ? 'failed'
    : latestTerminalEvent?.type === 'job_succeeded' ? 'succeeded'
    : activeJobId ? 'running'
    : 'idle'

  async function refreshData() {
    try {
      const [jobList, uploadList] = await Promise.all([listJobs(), listUploads()])
      setJobs(jobList)
      setUploads(uploadList)
      if (selectedFileIds.length === 0 && uploadList.length > 0) {
        setSelectedFileIds([uploadList[0].file_id])
      }
    } catch (refreshError) {
      setError(refreshError instanceof Error ? refreshError.message : '刷新失败')
    }
  }

  async function handleSubmit() {
    try {
      setSubmitting(true)
      setError(null)
      setNamingResult(null)

      if (isNamingIntent(prompt)) {
        setNamingLoading(true)
        const result = await suggestTitles({ prompt, uploaded_file_ids: selectedFileIds })
        setNamingResult(result)
        setNamingLoading(false)
        setSubmitting(false)
        return
      }

      const response = await createJob({
        prompt,
        uploaded_file_ids: selectedFileIds,
        desired_durations: [15, 30],
        desired_clip_count: 3,
      })
      setActiveJobId(response.job_id)
      await refreshData()
    } catch (submitError) {
      setNamingLoading(false)
      setError(submitError instanceof Error ? submitError.message : '提交失败')
    } finally {
      setSubmitting(false)
    }
  }

  async function handleUploadChange(event: ChangeEvent<HTMLInputElement>) {
    const files = Array.from(event.target.files ?? [])
    if (files.length === 0) return
    try {
      const saved = await uploadFiles(files)
      setUploads((current) => [...saved, ...current])
      setSelectedFileIds((current) => [...new Set([...saved.map((item) => item.file_id), ...current])])
    } catch (uploadError) {
      setError(uploadError instanceof Error ? uploadError.message : '上传失败')
    }
  }

  function toggleFile(fileId: string) {
    setSelectedFileIds((current) =>
      current.includes(fileId) ? current.filter((item) => item !== fileId) : [...current, fileId],
    )
  }

  const isLive = status === 'streaming'

  return (
    <div className="app-shell">
      {/* ── Top Bar ── */}
      <header className="top-bar">
        <div className="brand">
          <h1>Clip<span>Pilot</span></h1>
        </div>
        <div className="status-pills">
          <div className="status-pill">
            <span className={`status-dot${isLive ? ' live' : ''}`} />
            <strong>{isLive ? 'Running' : 'Idle'}</strong>
          </div>
          <div className="status-pill">
            Jobs <strong>{jobs.length}</strong>
          </div>
          <div className="status-pill">
            Files <strong>{uploads.length}</strong>
          </div>
        </div>
      </header>

      <div className="main-grid">
        {/* ── Sidebar ── */}
        <aside className="sidebar">
          <div className="sidebar-section">
            <h2>New Task</h2>
            <div className="field-group">
              <label>Prompt</label>
              <textarea
                placeholder={PLACEHOLDER}
                value={prompt}
                onChange={(e) => setPrompt(e.target.value)}
                rows={4}
              />
            </div>
            <div className="field-group">
              <label>Upload Video</label>
              <input type="file" multiple accept="video/*" onChange={handleUploadChange} />
            </div>
            {uploads.length > 0 && (
              <div className="upload-chips">
                {uploads.map((u) => (
                  <label key={u.file_id} className="upload-chip">
                    <input
                      type="checkbox"
                      checked={selectedFileIds.includes(u.file_id)}
                      onChange={() => toggleFile(u.file_id)}
                    />
                    {u.filename}
                  </label>
                ))}
              </div>
            )}
            <button
              className="btn-primary"
              onClick={handleSubmit}
              disabled={submitting || selectedFileIds.length === 0}
            >
              {submitting
                ? namingLoading ? '生成标题中…' : 'Generating…'
                : isNamingIntent(prompt) ? '生成标题' : 'Generate Clips'}
            </button>
            {error && <p className="error-text">{error}</p>}
          </div>

          <div className="sidebar-section">
            <h2>History</h2>
            {jobs.length === 0 ? (
              <p style={{ color: 'var(--text3)', fontSize: '.84rem' }}>No tasks yet</p>
            ) : (
              jobs.map((job) => (
                <button
                  key={job.job_id}
                  className={`job-item${activeJobId === job.job_id ? ' active' : ''}`}
                  onClick={() => setActiveJobId(job.job_id)}
                >
                  <div className="job-left">
                    <span className={`job-badge ${job.status}`}>{job.status}</span>
                    <span className="job-prompt">{job.prompt}</span>
                  </div>
                </button>
              ))
            )}
          </div>
        </aside>

        {/* ── Content ── */}
        <main className="content-area">
          {/* Naming result (synchronous, shown immediately) */}
          {namingLoading && (
            <div className="result-box">
              <div className="result-box-header">
                <span className="result-box-icon spinning">⏳</span>
                <span>正在分析视频，生成标题候选…</span>
              </div>
            </div>
          )}
          {namingResult && !namingLoading && (
            <NamingResultPanel result={namingResult} />
          )}

          {/* Clips pipeline result */}
          {runState === 'idle' && !activeJobId && !namingResult && !namingLoading ? (
            <div className="empty-state">
              <div className="empty-icon">🎬</div>
              <p>上传视频并提交任务，结果将在这里展示</p>
            </div>
          ) : activeJobId ? (
            <>
              {/* Pipeline progress */}
              <PipelineBar events={events} />

              {/* Error */}
              {runState === 'failed' && (
                <div className="result-box error-box">
                  <div className="result-box-header">
                    <span className="result-box-icon">✗</span>
                    <span>任务失败</span>
                  </div>
                  <p className="error-text">
                    {latestTerminalEvent?.type === 'job_failed'
                      ? latestTerminalEvent.message
                      : '任务失败，请查看事件日志了解详情。'}
                  </p>
                </div>
              )}

              {/* Result Box */}
              <ResultPanel
                jobId={activeJobId}
                payload={mergedPayload}
                exportPayload={exportPayload}
                runState={runState}
              />
            </>
          ) : null}
        </main>
      </div>
    </div>
  )
}

/* ── Pipeline Bar ── */
const STAGE_ORDER = ['intake', 'transcribe', 'segment', 'sample_frames', 'rank_highlights', 'rough_cut', 'subtitle', 'package', 'review_output']
const STAGE_LABELS: Record<string, string> = {
  intake: 'Intake', transcribe: 'Transcribe', segment: 'Segment',
  sample_frames: 'Frames', rank_highlights: 'Rank', rough_cut: 'Cut',
  subtitle: 'Subtitle', package: 'Package', review_output: 'Review',
}

function PipelineBar({ events }: { events: JobEvent[] }) {
  const stages = useMemo(() => {
    const map = new Map<string, 'completed' | 'active' | 'error'>()
    for (const e of events) {
      if (!e.stage || !STAGE_ORDER.includes(e.stage)) continue
      if (e.type === 'stage_completed') {
        map.set(e.stage, 'completed')
      } else if (e.type === 'stage_started') {
        if (!map.has(e.stage) || map.get(e.stage) !== 'completed') {
          map.set(e.stage, 'active')
        }
      } else if (e.type === 'job_failed') {
        const activeStage = [...map.entries()].find(([, v]) => v === 'active')
        if (activeStage) map.set(activeStage[0], 'error')
      }
    }
    return map
  }, [events])

  if (stages.size === 0) return null

  return (
    <div className="pipeline-bar">
      {STAGE_ORDER.map((stage, i) => {
        const state = stages.get(stage)
        const cls = state === 'completed' ? 'completed' : state === 'active' ? 'active' : state === 'error' ? 'error' : ''
        return (
          <span key={stage} style={{ display: 'contents' }}>
            <span className={`pipe-stage ${cls}`}>
              {state === 'completed' ? '✓' : state === 'error' ? '✗' : state === 'active' ? '●' : '○'}
              {' '}{STAGE_LABELS[stage] ?? stage}
            </span>
            {i < STAGE_ORDER.length - 1 && (
              <span className={`pipe-connector${state === 'completed' ? ' done' : ''}`} />
            )}
          </span>
        )
      })}
    </div>
  )
}

/* ── Helpers ── */
function mergePayloads(events: JobEvent[]): Record<string, unknown> | null {
  const merged: Record<string, unknown> = {
    transcript: [],
    candidate_segments: [],
    ranked_clips: [],
    subtitles: [],
  }
  let seenAnything = false

  for (const event of events) {
    const data = event.data as Record<string, unknown>
    if (!data || typeof data !== 'object') continue
    for (const key of ['transcript', 'candidate_segments', 'ranked_clips', 'subtitles'] as const) {
      const value = data[key]
      if (Array.isArray(value) && value.length > 0) {
        merged[key] = value
        seenAnything = true
      }
    }
    if (event.type === 'job_succeeded' && 'package' in data) {
      const pkg = data.package as Record<string, unknown>
      if (Array.isArray(pkg?.selected_clips) && pkg.selected_clips.length > 0) {
        merged.ranked_clips = pkg.selected_clips
        seenAnything = true
      }
      if (Array.isArray(pkg?.subtitles) && pkg.subtitles.length > 0) {
        merged.subtitles = pkg.subtitles
        seenAnything = true
      }
    }
  }
  return seenAnything ? merged : null
}

/* ── Naming Result Panel ── */
const STYLE_COLORS: Record<string, string> = {
  信息型: '#3b82f6',
  情感型: '#ec4899',
  悬念型: '#f59e0b',
  热点型: '#10b981',
  口语型: '#8b5cf6',
}

function NamingResultPanel({ result }: { result: NamingResult }) {
  return (
    <div className="result-box">
      <div className="result-box-header">
        <span className="result-box-icon">✏️</span>
        <span>标题候选（内容来源：{result.content_source}）</span>
      </div>
      <div className="result-box-body">
        <div className="highlight-list">
          {result.titles.map((c, i) => (
            <div key={i} className="highlight-item" style={{ cursor: 'default' }}>
              <div className="highlight-rank">#{i + 1}</div>
              <div className="highlight-content">
                <div className="highlight-title" style={{ fontSize: '1.05rem' }}>{c.title}</div>
                <div className="highlight-meta">
                  <span
                    className="meta-tag accent"
                    style={{ background: STYLE_COLORS[c.style] ?? '#6b7280', color: '#fff' }}
                  >
                    {c.style}
                  </span>
                  <span className="meta-tag">{c.rationale}</span>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
