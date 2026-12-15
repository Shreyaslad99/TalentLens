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
