import { forwardRef, type InputHTMLAttributes, type SelectHTMLAttributes, useId } from 'react'

const controlClass =
  'block w-full rounded-md border bg-surface px-3 py-2 text-sm text-text placeholder:text-muted focus:outline-none focus:ring-2 focus:ring-primary/30'

interface BaseProps {
  label: string
  error?: string
}

export const TextField = forwardRef<HTMLInputElement, BaseProps & InputHTMLAttributes<HTMLInputElement>>(
  function TextField({ label, error, id, className = '', ...rest }, ref) {
    const autoId = useId()
    const inputId = id ?? autoId
    return (
      <div className={className}>
        <label htmlFor={inputId} className="mb-1 block text-sm font-medium text-text">
          {label}
        </label>
        <input
          ref={ref}
          id={inputId}
          aria-invalid={Boolean(error)}
          aria-describedby={error ? `${inputId}-error` : undefined}
          className={`${controlClass} ${error ? 'border-danger' : 'border-border focus:border-primary'}`}
          {...rest}
        />
        {error && (
          <p id={`${inputId}-error`} className="mt-1 text-xs text-danger">
            {error}
          </p>
        )}
      </div>
    )
  },
)

export const SelectField = forwardRef<HTMLSelectElement, BaseProps & SelectHTMLAttributes<HTMLSelectElement>>(
  function SelectField({ label, error, id, className = '', children, ...rest }, ref) {
    const autoId = useId()
    const selectId = id ?? autoId
    return (
      <div className={className}>
        <label htmlFor={selectId} className="mb-1 block text-sm font-medium text-text">
          {label}
        </label>
        <select
          ref={ref}
          id={selectId}
          aria-invalid={Boolean(error)}
          className={`${controlClass} ${error ? 'border-danger' : 'border-border focus:border-primary'}`}
          {...rest}
        >
          {children}
        </select>
        {error && <p className="mt-1 text-xs text-danger">{error}</p>}
      </div>
    )
  },
)
