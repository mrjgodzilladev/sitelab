export const active = ['Aguardando', 'Validando destino', 'Coletando dados', 'Analisando']

export interface Finding {
  rule: string
  category: string
  state: string
  title: string
  severity: string
  evidence: string
  resource: string
  recommendation: string
  client: string
  limitation: string
}

export interface Metric {
  value: number
  unit: string
}

export interface Result {
  metadata: {
    final_url: string
    status: number
    content_type: string
    wire_bytes: number
    body_bytes: number
    elapsed_ms: number | null
    redirects: [number, string][]
  }
  findings: Finding[]
  resources: {url: string; kind: string; same_origin: boolean; state: string; http_status?: number}[]
  lighthouse?: {
    source: string
    version: string
    conditions: Record<string, unknown>
    environment: Record<string, unknown>
    metrics: Record<string, Metric>
    opportunities: {id: string; title: string; evidence: string; estimated_ms: number | null}[]
  }
}

export interface Audit {
  id: string
  url: string
  website: string
  created: string
  status: string
  demo: boolean
  error: string | null
  result?: Result
}

export interface Comparison {
  compatible: boolean
  configuration: {field: string; before: unknown; after: unknown}[]
  metrics: {name: string; before: Metric | null; after: Metric | null; delta: number | null}[]
  resolved: Finding[]
  new: Finding[]
  persistent: Finding[]
  missing: Finding[]
}

export function filterFindings(findings: Finding[], category: string, status: string) {
  return findings.filter(finding => (!category || finding.category === category) && (!status || finding.state === status))
}

export function metricText(metric: Metric | null | undefined) {
  return metric ? [metric.value.toLocaleString('pt-BR', {maximumFractionDigits: 4}), metric.unit].filter(Boolean).join(' ') : '—'
}

let token = ''
export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  if (!token) {
    const session = await fetch('/api/session')
    if (!session.ok) throw new Error('Não foi possível iniciar a sessão local.')
    token = (await session.json()).token
  }
  const headers = new Headers(options.headers)
  headers.set('X-SiteLab-Token', token)
  if (options.body) headers.set('Content-Type', 'application/json')
  const response = await fetch('/api' + path, {...options, headers})
  if (!response.ok) {
    if (response.status === 403) token = ''
    const error = await response.json().catch(() => null)
    throw new Error(typeof error?.detail === 'string' ? error.detail : 'A solicitação não pôde ser concluída.')
  }
  if (response.status === 204) return undefined as T
  if (response.headers.has('Content-Disposition')) return await response.blob() as T
  return response.json()
}
