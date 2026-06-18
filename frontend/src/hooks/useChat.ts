import { useCallback, useRef, useState } from 'react'
import { sendChatMessage, uploadFiles } from '../services/api'
import type { ChatEvent, UIChatMessage } from '../types'

function uuid(): string {
  return Math.random().toString(36).slice(2) + Date.now().toString(36)
}

interface ParseResult {
  events: Array<{ type: string; data: ChatEvent }>
  remainder: string
}

function parseSSEBuffer(raw: string): ParseResult {
  const events: Array<{ type: string; data: ChatEvent }> = []
  const blocks = raw.split('\n\n')
  const remainder = blocks.pop() ?? ''
  for (const block of blocks) {
    if (!block.trim()) continue
    let eventType = 'message'
    let dataLine = ''
    for (const line of block.split('\n')) {
      if (line.startsWith('event:')) eventType = line.slice(6).trim()
      else if (line.startsWith('data:')) dataLine = line.slice(5).trim()
    }
    if (!dataLine) continue
    try {
      const payload = JSON.parse(dataLine) as ChatEvent
      events.push({ type: eventType, data: payload })
    } catch {
      // skip malformed events
    }
  }
  return { events, remainder }
}

function applyEvent(msg: UIChatMessage, evt: ChatEvent): UIChatMessage {
  const events = [...msg.events, evt]
  switch (evt.type) {
    case 'thinking':
      return { ...msg, events, status: 'thinking' }
    case 'stage_started':
    case 'stage_completed':
    case 'intent_detected':
      return { ...msg, events, status: 'streaming' }
    case 'chat_message':
      return { ...msg, events, content: evt.message, status: 'streaming' }
    case 'clip_result':
    case 'title_result':
      return { ...msg, events, status: 'done' }
    case 'done':
      return { ...msg, events, status: 'done' }
    case 'error':
      return { ...msg, events, content: evt.message, status: 'error' }
    default:
      return { ...msg, events }
  }
}

export function useChat() {
  const [messages, setMessages] = useState<UIChatMessage[]>([])
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [isStreaming, setIsStreaming] = useState(false)
  const pendingAssistantId = useRef<string | null>(null)

  const uploadAndSend = useCallback(
    async (text: string, files: File[]) => {
      if (isStreaming) return

      let fileIds: string[] = []
      let fileNames: string[] = []

      if (files.length > 0) {
        try {
          const saved = await uploadFiles(files)
          fileIds = saved.map((f) => f.file_id)
          fileNames = saved.map((f) => f.filename)
        } catch (err) {
          const errMsg = err instanceof Error ? err.message : '上传失败'
          setMessages((prev) => [
            ...prev,
            {
              id: uuid(),
              role: 'assistant',
              content: `上传文件失败：${errMsg}`,
              attachedFileNames: [],
              attachedFileIds: [],
              events: [],
              status: 'error',
            },
          ])
          return
        }
      }

      const userMsg: UIChatMessage = {
        id: uuid(),
        role: 'user',
        content: text,
        attachedFileNames: fileNames,
        attachedFileIds: fileIds,
        events: [],
        status: 'done',
      }
      const assistantId = uuid()
      pendingAssistantId.current = assistantId
      const assistantMsg: UIChatMessage = {
        id: assistantId,
        role: 'assistant',
        content: '',
        attachedFileNames: [],
        attachedFileIds: [],
        events: [],
        status: 'thinking',
      }
      setMessages((prev) => [...prev, userMsg, assistantMsg])
      setIsStreaming(true)

      try {
        const response = await sendChatMessage({
          session_id: sessionId,
          message: text,
          uploaded_file_ids: fileIds,
        })
        const reader = response.body!.getReader()
        const decoder = new TextDecoder()
        let buffer = ''
        let currentSessionId = sessionId

        while (true) {
          const { done, value } = await reader.read()
          if (done) break
          buffer += decoder.decode(value, { stream: true })
          const { events: parsed, remainder } = parseSSEBuffer(buffer)
          buffer = remainder
          for (const { data: evt } of parsed) {
            if (!currentSessionId && evt.session_id) {
              currentSessionId = evt.session_id
              setSessionId(evt.session_id)
            }
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId ? applyEvent(m, evt) : m,
              ),
            )
            if (evt.type === 'done' || evt.type === 'error') {
              reader.cancel()
              return
            }
          }
        }
      } catch (err) {
        const errMsg = err instanceof Error ? err.message : '请求失败'
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantId
              ? { ...m, content: `错误：${errMsg}`, status: 'error' }
              : m,
          ),
        )
      } finally {
        setIsStreaming(false)
        pendingAssistantId.current = null
      }
    },
    [isStreaming, sessionId],
  )

  return { messages, sessionId, isStreaming, sendMessage: uploadAndSend }
}
