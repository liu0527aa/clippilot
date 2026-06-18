import { exportDownloadUrl } from '../services/api'
import type { ChatEvent, TitleCandidate, UIChatMessage } from '../types'

interface Props {
  message: UIChatMessage
}

const STAGE_ORDER = ['intake', 'transcribe', 'segment', 'sample_frames', 'rank_highlights', 'rough_cut', 'subtitle', 'package', 'review_output']
const STAGE_LABELS: Record<string, string> = {
  intake: 'Intake', transcribe: 'Transcribe', segment: 'Segment',
  sample_frames: 'Frames', rank_highlights: 'Rank', rough_cut: 'Cut',
  subtitle: 'Subtitle', package: 'Package', review_output: 'Review',
}

const STYLE_COLORS: Record<string, string> = {
  信息型: '#3b82f6', 情感型: '#ec4899', 悬念型: '#f59e0b',
  热点型: '#10b981', 口语型: '#8b5cf6',
}

function fmt(seconds: unknown): string {
  const s = Number(seconds ?? 0)
  const m = Math.floor(s / 60)
  const sec = (s % 60).toFixed(1)
  return m > 0 ? `${m}:${sec.padStart(4, '0')}` : `${sec}s`
}

function toArr<T>(v: unknown): T[] {
  return Array.isArray(v) ? (v as T[]) : []
}

/* ── Pipeline progress bar ── */
function PipelineProgress({ events }: { events: ChatEvent[] }) {
  const stages = new Map<string, 'completed' | 'active' | 'error'>()
  for (const e of events) {
    const stage = (e.data?.stage as string) ?? ''
    if (!STAGE_ORDER.includes(stage)) continue
    if (e.type === 'stage_completed') stages.set(stage, 'completed')
    else if (e.type === 'stage_started' && stages.get(stage) !== 'completed') stages.set(stage, 'active')
    else if (e.type === 'error') {
      const active = [...stages.entries()].find(([, v]) => v === 'active')
      if (active) stages.set(active[0], 'error')
    }
  }
  if (stages.size === 0) return null
  return (
    <div className="pipeline-bar" style={{ marginTop: 8 }}>
      {STAGE_ORDER.map((stage, i) => {
        const state = stages.get(stage)
        const cls = state === 'completed' ? 'completed' : state === 'active' ? 'active' : state === 'error' ? 'error' : ''
        return (
          <span key={stage} style={{ display: 'contents' }}>
            <span className={`pipe-stage ${cls}`}>
              {state === 'completed' ? '✓' : state === 'error' ? '✗' : state === 'active' ? '●' : '○'}{' '}{STAGE_LABELS[stage] ?? stage}
            </span>
            {i < STAGE_ORDER.length - 1 && <span className={`pipe-connector${state === 'completed' ? ' done' : ''}`} />}
          </span>
        )
      })}
    </div>
  )
}

/* ── Title result card ── */
function TitleResultCard({ titles }: { titles: TitleCandidate[] }) {
  return (
    <div className="result-box" style={{ marginTop: 8 }}>
      <div className="result-box-header">
        <span className="result-box-icon">✏️</span>
        <span>标题候选</span>
      </div>
      <div className="result-box-body">
        <div className="highlight-list">
          {titles.map((c, i) => (
            <div key={i} className="highlight-item" style={{ cursor: 'default' }}>
              <div className="highlight-rank">#{i + 1}</div>
              <div className="highlight-content">
                <div className="highlight-title">{c.title}</div>
                <div className="highlight-meta">
                  <span className="meta-tag accent" style={{ background: STYLE_COLORS[c.style] ?? '#6b7280', color: '#fff' }}>{c.style}</span>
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

/* ── Clip result card ── */
function ClipResultCard({ events }: { events: ChatEvent[] }) {
  const clipEvt = [...events].reverse().find((e) => e.type === 'clip_result')
  if (!clipEvt) return null
  const data = clipEvt.data as Record<string, unknown>
  const jobId = data.job_id as string | undefined
  const pkg = (data.package ?? data) as Record<string, unknown>
  const highlights = toArr<Record<string, unknown>>(data.ranked_clips ?? (pkg as Record<string, unknown>)?.selected_clips)
  const artifacts = toArr<Record<string, unknown>>((pkg as Record<string, unknown>)?.artifacts)
  const videoArtifacts = artifacts.filter((a) => String(a.name ?? '').toLowerCase().endsWith('.mp4'))
  if (highlights.length === 0 && videoArtifacts.length === 0) return null
  return (
    <div className="result-box" style={{ marginTop: 8 }}>
      <div className="result-box-header"><span className="result-box-icon">✓</span><span>剪辑结果</span></div>
      <div className="result-box-body">
        {videoArtifacts.length > 0 && (
          <div className="result-section">
            <h3 className="result-section-title">🎥 切片视频</h3>
            <div className="video-grid">
              {videoArtifacts.map((a) => {
                const name = String(a.name ?? 'clip.mp4')
                const href = jobId ? exportDownloadUrl(jobId, encodeURIComponent(name)) : '#'
                return (
                  <div key={name} className="video-card">
                    <div className="video-player-wrapper">
                      <video className="video-player" controls preload="metadata" src={href}>您的浏览器不支持视频播放</video>
                    </div>
                    <div className="video-label">{name}</div>
                  </div>
                )
              })}
            </div>
          </div>
        )}
        {highlights.length > 0 && (
          <div className="result-section">
            <h3 className="result-section-title">⭐ 高光片段</h3>
            <div className="highlight-list">
              {highlights.map((item, i) => (
                <div key={String(item.clip_id ?? i)} className="highlight-item">
                  <div className="highlight-rank">#{i + 1}</div>
                  <div className="highlight-content">
                    <div className="highlight-title">{String(item.title ?? '未命名片段')}</div>
                    <div className="highlight-rationale">{String(item.rationale ?? '')}</div>
                    <div className="highlight-meta">
                      <span className="meta-tag">{fmt(item.start_seconds)} – {fmt(item.end_seconds)}</span>
                      <span className="meta-tag accent">评分 {Number(item.score ?? 0).toFixed(2)}</span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

/* ── Typing indicator ── */
function TypingDots() {
  return (
    <span className="typing-dots">
      <span /><span /><span />
    </span>
  )
}

/* ── Main MessageBubble ── */
export function MessageBubble({ message }: Props) {
  const isUser = message.role === 'user'

  if (isUser) {
    return (
      <div className="chat-bubble chat-bubble-user">
        <div className="bubble-text">{message.content}</div>
        {message.attachedFileNames.length > 0 && (
          <div className="bubble-attachments">
            {message.attachedFileNames.map((name) => (
              <span key={name} className="attachment-chip">📎 {name}</span>
            ))}
          </div>
        )}
      </div>
    )
  }

  const titleEvt = [...message.events].reverse().find((e) => e.type === 'title_result')
  const titles = titleEvt ? toArr<TitleCandidate>((titleEvt.data as Record<string, unknown>).titles) : []
  const hasClip = message.events.some((e) => e.type === 'clip_result')
  const hasPipeline = message.events.some((e) => e.type === 'stage_started' || e.type === 'stage_completed')

  return (
    <div className="chat-bubble chat-bubble-assistant">
      {message.status === 'thinking' && !message.content && <TypingDots />}
      {message.content && <div className="bubble-text" style={{ whiteSpace: 'pre-wrap' }}>{message.content}</div>}
      {hasPipeline && <PipelineProgress events={message.events} />}
      {hasClip && <ClipResultCard events={message.events} />}
      {titles.length > 0 && <TitleResultCard titles={titles} />}
    </div>
  )
}
