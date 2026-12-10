const styles = {
  ok: 'bg-success/10 text-success',
  warning: 'bg-warning/10 text-warning',
  error: 'bg-danger/10 text-danger',
} as const

export function StatusBadge({ tone, label }: { tone: keyof typeof styles; label: string }) {
  return <span className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${styles[tone]}`}>{label}</span>
}
