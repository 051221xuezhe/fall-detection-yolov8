export function fmtTime(value, withDate = false) {
  if (!value) return '—'
  const text = String(value).replace('T', ' ')
  return withDate ? text.slice(0, 16) : text.slice(11, 16)
}

export function fmtDate(value) {
  if (!value) return '—'
  return String(value).replace('T', ' ').slice(0, 16)
}

export function levelText(level) {
  return level === 1 ? '一级 · 高危' : level === 2 ? '二级 · 确认' : '三级 · 疑似'
}

export function levelClass(level) {
  return level === 1 ? 'danger' : level === 2 ? 'warn' : 'info'
}

export function statusText(status) {
  const map = {
    PENDING: '待接单',
    ACCEPTED: '已接单',
    ARRIVED: '已到场',
    CLOSED: '已关闭',
    FALSE_ALARM: '误报'
  }
  return map[status] || status
}

export function statusType(status) {
  const map = {
    PENDING: 'danger',
    ACCEPTED: 'warning',
    ARRIVED: 'primary',
    CLOSED: 'success',
    FALSE_ALARM: 'info'
  }
  return map[status] || 'info'
}

export function secondsText(value) {
  if (value === null || value === undefined) return '—'
  if (value < 60) return `${value.toFixed(0)} 秒`
  return `${(value / 60).toFixed(1)} 分`
}

export function downloadCsv(filename, rows) {
  const csv = rows.map((row) => row.map((cell) => `"${String(cell ?? '').replaceAll('"', '""')}"`).join(',')).join('\n')
  const blob = new Blob([`\ufeff${csv}`], { type: 'text/csv;charset=utf-8' })
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  link.download = filename
  link.click()
  URL.revokeObjectURL(link.href)
}
