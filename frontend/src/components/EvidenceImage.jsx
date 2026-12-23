import { useEffect, useState } from 'react'
import { apiBlob } from '../lib/api'

export default function EvidenceImage({ path, alt, className = '', onClick }) {
  const [url, setUrl] = useState(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    if (!path) return undefined
    let cancelled = false
    let objectUrl = null
    setUrl(null)
    setFailed(false)
    apiBlob(path)
      .then((blob) => {
        if (cancelled) return
        objectUrl = URL.createObjectURL(blob)
        setUrl(objectUrl)
      })
      .catch(() => {
        if (!cancelled) setFailed(true)
      })
    return () => {
      cancelled = true
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [path])

  if (failed) {
    return (
      <div className={`flex items-center justify-center bg-ink-950/60 text-xs text-slate-600 ${className}`}>
        Bukti tidak tersedia
      </div>
    )
  }

  if (!url) {
    return (
      <div className={`flex items-center justify-center bg-ink-950/60 ${className}`}>
        <div className="h-6 w-6 animate-spin rounded-full border-2 border-white/10 border-t-signal" />
      </div>
    )
  }

  return (
    <img
      src={url}
      alt={alt || 'Bukti deteksi'}
      onClick={onClick}
      className={`${className} ${onClick ? 'cursor-zoom-in' : ''}`}
    />
  )
}
