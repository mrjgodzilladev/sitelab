export const active = ['Aguardando', 'Validando destino', 'Coletando dados', 'Analisando', 'Finalizando']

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
  url?: string
  source?: string
  version?: number
  confidence?: string
  comparison_reason?: string
  excerpt?: string | null
  evidence_kind?: string
}

export interface Metric {
  value: number
  unit: string
}

export interface Result {
  metadata: {
    final_url: string
    status: number | null
    title?: string
    analyzed_at?: string
    analyzer_version?: number
    content_type: string
    wire_bytes: number | null
    body_bytes: number | null
    elapsed_ms: number | null
    redirects: [number, string][]
  }
  pages?: {url:string; depth:number; parent:string | null; error:string | null; result:Result | null}[]
  limits?: string[]
  duplicate_groups?: string[][]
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
  project_id?: string | null
  progress?: {pages:number; queued:number}
}

export interface Comparison {
  compatible: boolean
  configuration: {field: string; before: unknown; after: unknown}[]
  metrics: {name: string; before: Metric | null; after: Metric | null; delta: number | null}[]
  resolved: Finding[]
  new: Finding[]
  persistent: Finding[]
  missing: Finding[]
  changed: Finding[]
  regressed: Finding[]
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

export interface Project {
  id: string
  name: string
  url: string
  objectives: string
  notes: string
  max_pages: number
  max_depth: number
  archived: boolean
  client_id: string | null
}

export interface Task {
  id: string
  audit_id: string
  verification?: {verified: boolean; audit_id: string}
  page: string
  finding: Finding
  status: 'Planejado' | 'Em andamento' | 'Aguardando verificação'
  priority: 'Alta' | 'Média' | 'Baixa'
  notes: string
  impact: string
  effort: string
  checklist?: {source:boolean; implementation:boolean; tests:boolean}
}

export function downloadFile(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = name
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export interface Client {
  id: string
  name: string
  website: string
  notes: string
  archived?: boolean
  next_action: string
  status: string
}
