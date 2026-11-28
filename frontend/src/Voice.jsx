import { useEffect, useRef, useState } from 'react'
import { AudioLines, LoaderCircle, Mic, Send, Sparkles, Square, Volume2 } from 'lucide-react'
import { api } from './api'
import { readable } from './format'
import { Badge, Notice } from './ui'

const recognitionErrors = {
  'not-allowed': 'Microphone permission was denied. You can still type your question.',
  'service-not-allowed': 'Speech recognition is blocked in this browser. You can still type your question.',
  'audio-capture': 'No microphone is available.',
  'no-speech': 'No speech was detected. Try again or type your question.',
  network: 'The browser speech recognition service could not be reached.',
}

export default function Voice({ period }) {
  const [text, setText] = useState('')
  const [listening, setListening] = useState(false)
  const [busy, setBusy] = useState(false)
  const [response, setResponse] = useState(null)
  const [audio, setAudio] = useState(null)
  const [audioBusy, setAudioBusy] = useState(false)
  const [error, setError] = useState(null)
  const [micError, setMicError] = useState(null)
  const [audioError, setAudioError] = useState(null)
  const recognition = useRef(null)
  const request = useRef(null)
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition

  useEffect(() => () => {
    const recognizer = recognition.current
    if (recognizer) {
      recognizer.onend = recognizer.onresult = recognizer.onerror = null
      recognizer.abort()
    }
    request.current?.abort()
  }, [])

  useEffect(() => () => {
    if (audio) URL.revokeObjectURL(audio)
  }, [audio])

  function toggleMicrophone() {
    if (recognition.current) {
      recognition.current.stop()
      return
    }
    setMicError(null)
    const recognizer = new SpeechRecognition()
    const prefix = text.trim()
    recognizer.lang = 'en-US'
    recognizer.interimResults = true
    recognizer.onresult = (event) => {
      const transcript = Array.from(event.results, (result) => result[0].transcript).join(' ').trim()
      setText([prefix, transcript].filter(Boolean).join(' ').slice(0, 4000))
    }
    recognizer.onerror = (event) => {
      if (event.error !== 'aborted') setMicError(recognitionErrors[event.error] ?? 'Speech recognition failed. Try again or type your question.')
    }
    recognizer.onend = () => {
      recognition.current = null
      setListening(false)
    }
    try {
      recognizer.start()
      recognition.current = recognizer
      setListening(true)
    } catch {
      setMicError('The microphone could not start. You can still type your question.')
    }
  }

  async function ask(event) {
    event.preventDefault()
    if (!text.trim() || listening || busy || audioBusy) return
    const controller = new AbortController()
    request.current = controller
    setBusy(true)
    setError(null)
    setResponse(null)
    setAudio(null)
    setAudioError(null)
    try {
      const answer = await api.voiceCommand({
        ...period, text: text.trim(), language: 'en', synthesize_audio: false,
      }, controller.signal)
      setResponse(answer)
    } catch (failure) {
      if (!controller.signal.aborted) setError(failure.message)
    } finally {
      if (!controller.signal.aborted) setBusy(false)
    }
  }

  async function generateAudio() {
    if (audioBusy || !response?.message) return
    const controller = new AbortController()
    request.current = controller
    setAudioBusy(true)
    setAudioError(null)
    try {
      const speech = await api.speech({ text: response.message.slice(0, 4000) }, controller.signal)
      const bytes = Uint8Array.from(atob(speech.audio_base64), (character) => character.charCodeAt(0))
      if (!bytes.length) throw new Error('ElevenLabs did not return audio.')
      setAudio(URL.createObjectURL(new Blob([bytes], { type: speech.audio_mime_type || 'audio/mpeg' })))
    } catch (failure) {
      if (!controller.signal.aborted) setAudioError(failure.message)
    } finally {
      if (!controller.signal.aborted) setAudioBusy(false)
    }
  }

  return (
    <section id="assistant" className="panel section-card voice-panel" aria-labelledby="assistant-title">
      <header className="panel-heading">
        <span className="icon-tile violet"><AudioLines size={20} /></span>
        <div className="panel-title"><h2 id="assistant-title">Voice assistant</h2><p>Ask about this reporting period</p></div>
      </header>
      <div className={`voice-console${listening ? ' listening' : ''}`}>
        <button type="button" className="mic-button" disabled={!SpeechRecognition || busy} onClick={toggleMicrophone} aria-label={listening ? 'Stop recording' : 'Start recording'} aria-pressed={listening}>
          {listening ? <Square size={20} /> : <Mic size={24} />}
        </button>
        <p role="status">{listening ? 'Listening…' : SpeechRecognition ? 'Tap to speak' : 'Microphone unavailable'}</p>
        <span>{listening ? 'Transcription appears below' : SpeechRecognition ? 'Or type a question below' : 'Type your question below'}</span>
      </div>
      {micError && <Notice tone="warning">{micError}</Notice>}
      <form className="voice-form" onSubmit={ask}>
        <label htmlFor="voice-input" className="sr-only">Question or microphone transcript</label>
        <textarea id="voice-input" value={text} onChange={(event) => setText(event.target.value)} maxLength={4000} rows="2" placeholder="Where can we reduce cloud spend?" readOnly={listening} disabled={busy} required />
        <button type="submit" className="button primary send-button" disabled={!text.trim() || listening || busy || audioBusy} aria-label="Send question">
          {busy ? <LoaderCircle size={19} className="spin" /> : <Send size={18} />}
        </button>
      </form>
      {busy && <p className="form-hint" role="status">Analyzing your question…</p>}
      {error && <Notice>{error}</Notice>}
      {response && (
        <div className="voice-response" aria-live="polite">
          <div className="voice-response-label"><Sparkles size={16} /><strong>Assistant</strong><Badge>{readable(response.intent)}</Badge></div>
          <p>{response.message}</p>
          {response.requires_confirmation && <Notice tone="warning">This request requires a separate authorized action in the Vault or with your cloud administrator.</Notice>}
          {audio ? <audio controls src={audio} aria-label="Assistant response from ElevenLabs" onError={() => { setAudio(null); setAudioError('The generated audio could not be played.') }} /> : (
            <button disabled={audioBusy} className="button secondary" type="button" onClick={generateAudio}>
              {audioBusy ? <LoaderCircle size={16} className="spin" /> : <Volume2 size={17} />}{audioBusy ? 'Generating audio…' : 'Listen with ElevenLabs'}
            </button>
          )}
          {audioError && <Notice>{audioError}</Notice>}
        </div>
      )}
    </section>
  )
}
