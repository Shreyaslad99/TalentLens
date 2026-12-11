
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
    <div className={`flex flex-col gap-2.5 ${className}`}>
      <label
        htmlFor={inputId}
        className="text-sm font-semibold tracking-tight text-foreground"
      >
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
        className={`group flex min-h-52 flex-col items-center justify-center rounded-2xl border-2 border-dashed px-5 py-8 text-center transition-all duration-200 sm:px-8 ${
          disabled
            ? 'cursor-not-allowed opacity-60'
            : 'cursor-pointer focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring'
        } ${
          displayedError
            ? 'border-destructive/60 bg-destructive/5'
            : isDragging
              ? 'scale-[1.01] border-primary bg-primary/5 shadow-md shadow-primary/5'
              : 'border-border bg-card hover:border-primary/50 hover:bg-primary/[0.02] hover:shadow-sm'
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

        <div
          className={`mb-4 flex h-14 w-14 items-center justify-center rounded-2xl transition-colors duration-200 ${
            displayedError
              ? 'bg-destructive/10 text-destructive'
              : isDragging
                ? 'bg-primary text-white'
                : 'bg-primary/10 text-primary group-hover:bg-primary/15'
          }`}
        >
          <svg
            className="h-7 w-7"
            xmlns="http://www.w3.org/2000/svg"
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
            strokeWidth={1.6}
            aria-hidden="true"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5m-13.5-9L12 3m0 0l4.5 4.5M12 3v13.5"
            />
          </svg>
        </div>

        {selectedFile ? (
          <div className="w-full space-y-2">
            <div className="flex items-center justify-center gap-2">
              <svg
                className="h-4 w-4 shrink-0 text-emerald-600"
                viewBox="0 0 20 20"
                fill="currentColor"
                aria-hidden="true"
              >
                <path
                  fillRule="evenodd"
                  d="M16.704 5.29a1 1 0 01.006 1.414l-7.2 7.2a1 1 0 01-1.414 0l-3.2-3.2A1 1 0 016.31 9.29l2.493 2.493 6.493-6.493a1 1 0 011.408 0z"
                  clipRule="evenodd"
                />
              </svg>
              <p className="max-w-full truncate text-sm font-semibold text-foreground">
                {selectedFile.name}
              </p>
            </div>

            <p className="text-xs text-muted-foreground">
              {(selectedFile.size / 1024).toFixed(1)} KB — Click or drop a file to replace
            </p>
          </div>
        ) : (
          <div className="space-y-2">
            <p className="text-sm font-semibold text-foreground">
              {isDragging ? (
                'Drop your resume here'
              ) : (
                <>
                  Drop your resume here, or{' '}
                  <span className="text-primary underline underline-offset-4">
                    browse files
                  </span>
                </>
              )}
            </p>

            <p className="text-xs text-muted-foreground">
              PDF or DOCX up to 5 MB
            </p>
          </div>
        )}

        <div className="mt-5 flex flex-wrap items-center justify-center gap-2">
          <span className="rounded-lg border border-border bg-background px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider text-muted-foreground">
            PDF
          </span>
          <span className="rounded-lg border border-border bg-background px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider text-muted-foreground">
            DOCX
          </span>
          <span className="text-[10px] font-medium text-muted-foreground">
            Max. 5 MB
          </span>
        </div>
      </div>

      {displayedError && (
        <p
          id={errorId}
          role="alert"
          className="flex items-start gap-2 text-xs font-medium text-destructive"
        >
          <svg
            className="mt-0.5 h-3.5 w-3.5 shrink-0"
            viewBox="0 0 20 20"
            fill="currentColor"
            aria-hidden="true"
          >
            <path
              fillRule="evenodd"
              d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.293 7.293a1 1 0 011.414 0L10 8.586l.293-1.293a1 1 0 111.414 1.414L11.414 10l1.293 1.293a1 1 0 01-1.414 1.414L10 11.414l-1.293 1.293a1 1 0 01-1.414-1.414L8.586 10 7.293 8.707a1 1 0 010-1.414z"
              clipRule="evenodd"
            />
          </svg>
          {displayedError}
        </p>
      )}
    </div>
  )
}
