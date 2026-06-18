import { exportDownloadUrl } from '../services/api'

interface ResultPanelProps {
  jobId: string | null
  payload: Record<string, unknown> | null
  exportPayload: Record<string, unknown> | null
  runState: 'idle' | 'running' | 'succeeded' | 'failed'
}

function toArray<T>(value: unknown): T[] {
  return Array.isArray(value) ? (value as T[]) : []
}

export function ResultPanel({ jobId, payload, exportPayload, runState }: ResultPanelProps) {
  if (runState === 'running') {
    return (
      <div className="result-box">
        <div className="result-box-header">
          <span className="result-box-icon spinning">⏳</span>
          <span>处理中...</span>
        </div>
        <div className="result-box-body">
          <p className="result-placeholder">AI 正在分析视频内容，请稍候...</p>
        </div>
      </div>
    )
  }

  if (runState === 'failed') return null

  if (!payload && !exportPayload) return null

  const packagePayload = (exportPayload?.package ?? exportPayload) as Record<string, unknown> | null
  const highlights = toArray<Record<string, unknown>>(payload?.ranked_clips)
  const transcript = toArray<Record<string, unknown>>(payload?.transcript)
  const subtitles = toArray<Record<string, unknown>>(payload?.subtitles)
  const packaging = toArray<Record<string, unknown>>(packagePayload?.packaging)
  const artifacts = toArray<Record<string, unknown>>(packagePayload?.artifacts)
  const roughCuts = toArray<Record<string, unknown>>(packagePayload?.rough_cut_plans)

  // Collect video artifacts (mp4 files)
  const videoArtifacts = artifacts.filter((a) => {
    const name = String(a.name ?? '').toLowerCase()
    return name.endsWith('.mp4')
  })

  // Collect non-video artifacts
  const otherArtifacts = artifacts.filter((a) => {
    const name = String(a.name ?? '').toLowerCase()
    return !name.endsWith('.mp4')
  })

  const hasContent = highlights.length > 0 || transcript.length > 0 || packaging.length > 0 || videoArtifacts.length > 0 || subtitles.length > 0

  if (!hasContent) return null

  return (
    <div className="result-box">
      <div className="result-box-header">
        <span className="result-box-icon">✓</span>
        <span>处理结果</span>
      </div>
      <div className="result-box-body">
        {/* Summary */}
        {packagePayload?.summary && (
          <div className="result-section">
            <div className="result-summary">{String(packagePayload.summary)}</div>
          </div>
        )}

        {/* Video Clips - the main attraction */}
        {videoArtifacts.length > 0 && (
          <div className="result-section">
            <h3 className="result-section-title">🎥 切片视频</h3>
            <div className="video-grid">
              {videoArtifacts.map((artifact) => {
                const name = String(artifact.name ?? 'clip.mp4')
                const href = jobId ? exportDownloadUrl(jobId, encodeURIComponent(name)) : '#'
                return (
                  <div key={name} className="video-card">
                    <div className="video-player-wrapper">
                      <video
                        className="video-player"
                        controls
                        preload="metadata"
                        src={href}
                      >
                        您的浏览器不支持视频播放
                      </video>
                    </div>
                    <div className="video-label">{name}</div>
                  </div>
                )
              })}
            </div>
          </div>
        )}

        {/* Ranked Highlights */}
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
                      <span className="meta-tag">
                        {fmt(item.start_seconds)} – {fmt(item.end_seconds)}
                      </span>
                      <span className="meta-tag accent">
                        评分 {Number(item.score ?? 0).toFixed(2)}
                      </span>
                      {item.style_tag && (
                        <span className="meta-tag">{String(item.style_tag)}</span>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Transcript */}
        {transcript.length > 0 && (
          <div className="result-section">
            <h3 className="result-section-title">📝 转写文本</h3>
            <div className="transcript-box">
              {transcript.map((item) => (
                <div key={String(item.chunk_id)} className="transcript-row">
                  <span className="transcript-time">
                    {fmt(item.start_seconds)} – {fmt(item.end_seconds)}
                  </span>
                  <span className="transcript-text">{String(item.text ?? '')}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Packaging Suggestions */}
        {packaging.length > 0 && (
          <div className="result-section">
            <h3 className="result-section-title">📦 包装建议</h3>
            <div className="packaging-list">
              {packaging.map((item, i) => (
                <div key={`pkg-${i}`} className="packaging-item">
                  <div className="packaging-title">{String(item.title ?? '')}</div>
                  <div className="packaging-copy">{String(item.cover_copy ?? '')}</div>
                  {toArray<string>(item.hashtags).length > 0 && (
                    <div className="packaging-tags">
                      {toArray<string>(item.hashtags).map((tag) => (
                        <span key={tag} className="hashtag">#{tag}</span>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Subtitles */}
        {subtitles.length > 0 && (
          <div className="result-section">
            <h3 className="result-section-title">💬 字幕</h3>
            <div className="subtitle-list">
              {subtitles.map((item) => (
                <div key={String(item.asset_id)} className="subtitle-item">
                  <div className="subtitle-format">{String(item.format ?? '').toUpperCase()}</div>
                  <pre className="subtitle-preview">
                    {toArray<string>(item.preview_lines).join('\n')}
                  </pre>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Downloads */}
        {otherArtifacts.length > 0 && (
          <div className="result-section">
            <h3 className="result-section-title">📥 下载文件</h3>
            <div className="download-list">
              {otherArtifacts.map((artifact) => {
                const name = String(artifact.name ?? 'file')
                const href = jobId ? exportDownloadUrl(jobId, encodeURIComponent(name)) : '#'
                return (
                  <a key={name} href={href} className="download-link" target="_blank" rel="noreferrer">
                    ↓ {name}
                  </a>
                )
              })}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

function fmt(seconds: unknown): string {
  const s = Number(seconds ?? 0)
  const m = Math.floor(s / 60)
  const sec = (s % 60).toFixed(1)
  return m > 0 ? `${m}:${sec.padStart(4, '0')}` : `${sec}s`
}
