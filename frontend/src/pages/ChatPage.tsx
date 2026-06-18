import { useEffect, useRef, useState } from 'react'
import type { ChangeEvent, KeyboardEvent } from 'react'
import { MessageBubble } from '../components/MessageBubble'
import { useChat } from '../hooks/useChat'

export function ChatPage() {
  const { messages, isStreaming, sendMessage } = useChat()
  const [text, setText] = useState('')
  const [pendingFiles, setPendingFiles] = useState<File[]>([])
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  function handleFileChange(e: ChangeEvent<HTMLInputElement>) {
    const files = Array.from(e.target.files ?? [])
    if (files.length > 0) setPendingFiles((prev) => [...prev, ...files])
    e.target.value = ''
  }

  function removeFile(index: number) {
    setPendingFiles((prev) => prev.filter((_, i) => i !== index))
  }

  async function handleSend() {
    const trimmed = text.trim()
    if (!trimmed && pendingFiles.length === 0) return
    if (isStreaming) return
    const filesToSend = [...pendingFiles]
    setText('')
    setPendingFiles([])
    await sendMessage(trimmed || '请分析这个视频', filesToSend)
  }

  function handleKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      void handleSend()
    }
  }

  return (
    <div className="chat-shell">
      <header className="chat-header">
        <h1 className="chat-brand">Clip<span>Pilot</span></h1>
        <div className="chat-status">
          <span className={`status-dot${isStreaming ? ' live' : ''}`} />
          <span>{isStreaming ? 'Processing…' : 'Ready'}</span>
        </div>
      </header>

      <div className="chat-messages">
        {messages.length === 0 && (
          <div className="chat-empty">
            <div className="chat-empty-icon">🎬</div>
            <p>上传视频，然后告诉我你想做什么</p>
            <ul className="chat-suggestions">
              <li onClick={() => setText('帮我剪3个15秒高光片段')}>帮我剪3个15秒高光片段</li>
              <li onClick={() => setText('给这个视频起一个标题')}>给这个视频起一个标题</li>
              <li onClick={() => setText('总结视频内容')}>总结视频内容</li>
              <li onClick={() => setText('生成字幕')}>生成字幕</li>
            </ul>
          </div>
        )}
        {messages.map((msg) => (
          <div key={msg.id} className={`chat-row chat-row-${msg.role}`}>
            <MessageBubble message={msg} />
          </div>
        ))}
        <div ref={messagesEndRef} />
      </div>

      <div className="chat-input-area">
        {pendingFiles.length > 0 && (
          <div className="pending-files">
            {pendingFiles.map((f, i) => (
              <span key={i} className="pending-file-chip">
                📎 {f.name}
                <button onClick={() => removeFile(i)} className="remove-file-btn">×</button>
              </span>
            ))}
          </div>
        )}
        <div className="chat-input-row">
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept="video/*"
            style={{ display: 'none' }}
            onChange={handleFileChange}
          />
          <button
            className="attach-btn"
            title="上传视频"
            onClick={() => fileInputRef.current?.click()}
          >
            📎
          </button>
          <textarea
            className="chat-textarea"
            placeholder="输入消息，例如「帮我剪3个高光片段」…（Enter 发送，Shift+Enter 换行）"
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={handleKeyDown}
            rows={1}
          />
          <button
            className="send-btn"
            onClick={handleSend}
            disabled={isStreaming || (!text.trim() && pendingFiles.length === 0)}
          >
            {isStreaming ? '…' : '发送'}
          </button>
        </div>
      </div>
    </div>
  )
}
