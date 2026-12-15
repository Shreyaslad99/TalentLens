import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import Dropzone from '../components/Dropzone'
import { MAX_RESUME_BYTES } from '../components/resumeValidation'

describe('Dropzone', () => {
  it('rejects unsupported file types', () => {
    const onFileSelect = vi.fn()
    const { container } = render(<Dropzone onFileSelect={onFileSelect} />)
    const input = container.querySelector('input[type="file"]')

    const badFile = new File(['hello'], 'notes.txt', { type: 'text/plain' })
    fireEvent.change(input, { target: { files: [badFile] } })

    expect(screen.getByRole('alert')).toHaveTextContent(/unsupported file type/i)
    expect(onFileSelect).toHaveBeenCalledWith(null, expect.stringMatching(/unsupported file type/i))
  })

  it('rejects oversized files (> 5 MB)', () => {
    const onFileSelect = vi.fn()
    const { container } = render(<Dropzone onFileSelect={onFileSelect} />)
    const input = container.querySelector('input[type="file"]')

    const bigFile = new File(['x'], 'big.pdf', { type: 'application/pdf' })
    Object.defineProperty(bigFile, 'size', { value: MAX_RESUME_BYTES + 1 })
    fireEvent.change(input, { target: { files: [bigFile] } })

    expect(screen.getByRole('alert')).toHaveTextContent(/too large/i)
    expect(onFileSelect).toHaveBeenCalledWith(null, expect.stringMatching(/too large/i))
  })

  it('accepts a valid PDF file under 5 MB', () => {
    const onFileSelect = vi.fn()
    const { container } = render(<Dropzone onFileSelect={onFileSelect} />)
    const input = container.querySelector('input[type="file"]')

    const pdfFile = new File(['%PDF-1.4 resume'], 'resume.pdf', { type: 'application/pdf' })
    fireEvent.change(input, { target: { files: [pdfFile] } })

    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    expect(onFileSelect).toHaveBeenCalledWith(pdfFile, null)
  })
})
