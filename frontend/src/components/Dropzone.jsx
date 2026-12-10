import { useId, useRef, useState } from 'react'

export const MAX_RESUME_BYTES = 5 * 1024 * 1024
const ALLOWED_EXTENSIONS = ['.pdf', '.docx']
const ALLOWED_MIME_TYPES = new Set([
  'application/pdf',
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
])

export function validateResumeFile(file) {
  if (!file) return 'Please select a PDF or DOCX file.'
  const name = (file.name || '').toLowerCase()
  const hasValidExt = ALLOWED_EXTENSIONS.some((ext) => name.endsWith(ext))
  const hasValidMime = !file.type || ALLOWED_MIME_TYPES.has(file.type)

  if (!hasValidExt || !hasValidMime) {
    return 'Unsupported file type. Please upload a PDF or DOCX file.'
  }
  if (file.size === 0) {
    return 'The selected file is empty.'
  }
  if (file.size > MAX_RESUME_BYTES) {
    return 'File is too large. Maximum allowed size is 5 MB.'
  }
  return null
}

export default function Dropzone({
  onFileSelect,
  selectedFile = null,
  error: externalError = '',
  label = 'Upload Resume (PDF or DOCX, max 5 MB)',
  disabled = false,
  className = '',
}) {
  const inputRef = useRef(null)
  const inputId = useId()
  const errorId = useId()
  const [isDragging, setIsDragging] = useState(false)
  const [internalError, setInternalError] = useState('')

  const displayedError = externalError || internalError

  const handleFile = (file) => {
    if (!file) return
    const validationError = validateResumeFile(file)
    if (validationError) {
      setInternalError(validationError)
      onFileSelect?.(null, validationError)
      return
    }
    setInternalError('')
    onFileSelect?.(file, null)
  }

  const handleKeyDown = (e) => {
    if (disabled) return
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault()
      inputRef.current?.click()
    }
  }

  return (
    <div className={`flex flex-col gap-2 ${className}`}>
      <label htmlFor={inputId} className="text-sm font-medium text-foreground">
        {label}
      </label>
      <div
        role="button"
        tabIndex={disabled ? -1 : 0}
        aria-disabled={disabled}
        aria-describedby={displayedError ? errorId : undefined}
        onClick={() => !disabled && inputRef.current?.click()}
        onKeyDown={handleKeyDown}
        onDragOver={(e) => {
          e.preventDefault()
          if (!disabled) setIsDragging(true)
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={(e) => {
          e.preventDefault()
          setIsDragging(false)
          if (disabled) return
          const file = e.dataTransfer?.files?.[0]
          handleFile(file)
        }}
        className={`flex flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-8 text-center transition-colors duration-150 ${
          disabled ? 'cursor-not-allowed opacity-60' : 'cursor-pointer'
        } ${
          displayedError
            ? 'border-destructive bg-destructive/5'
            : isDragging
              ? 'border-primary bg-primary/5'
              : 'border-border bg-card hover:border-primary'
        }`}
      >
        <input
          ref={inputRef}
          id={inputId}
          type="file"
          accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
          disabled={disabled}
          className="sr-only"
          onChange={(e) => {
            const file = e.target.files?.[0]
            handleFile(file)
          }}
        />
        <svg
          className="mb-3 h-8 w-8 text-primary"
          xmlns="http://www.w3.org/2000/svg"
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
          strokeWidth={1.5}
          aria-hidden="true"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5m-13.5-9L12 3m0 0l4.5 4.5M12 3v13.5"
          />
        </svg>
        {selectedFile ? (
          <div className="space-y-1">
            <p className="text-sm font-semibold text-foreground">{selectedFile.name}</p>
            <p className="text-xs text-muted-foreground">
              {(selectedFile.size / 1024).toFixed(1)} KB — Click or drop a file to replace
            </p>
          </div>
        ) : (
          <div className="space-y-1">
            <p className="text-sm font-medium text-foreground">
              Drop your resume here, or <span className="text-primary underline">browse files</span>
            </p>
            <p className="text-xs text-muted-foreground">PDF or DOCX up to 5 MB</p>
          </div>
        )}
      </div>
      {displayedError && (
        <p id={errorId} role="alert" className="text-xs font-medium text-destructive">
          {displayedError}
        </p>
      )}
    </div>
  )
}
