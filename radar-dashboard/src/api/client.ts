import { useApiKeyStore } from '@/stores/apiKey'

export class ApiError extends Error {
  status: number

  constructor(status: number, detail: string) {
    super(detail)
    this.name = 'ApiError'
    this.status = status
  }
}

export interface RepositoryRead {
  id: number
  name: string
  path: string
  global_score: number | null
  audit_status: 'scored' | 'not_yet_audited'
}

export interface FindingReport {
  id: number
  severity: string
  description: string
  file: string | null
  line: number | null
  status: string
  human_verdict: string
  verdict_note: string | null
  recommendation: string | null
}

export interface CriterionReport {
  id: number
  name: string
  status: 'scored' | 'not_applicable' | 'not_yet_audited'
  /** False when radar-audit has no normalizer for this criterion yet. */
  implemented: boolean
  value: number | null
  na_reason: string | null
  /** Set when the score comes from the deployed application, not from the audited commit. */
  measured_host: string | null
  measured_at: string | null
  /** First page only; `getCriterionFindings` serves the rest. */
  findings: FindingReport[]
  findings_total: number
  /** Findings not dismissed as false positives, by severity; absent severities are omitted. */
  severity_counts: Record<string, number>
  dismissed_count: number
}

export interface CategoryReport {
  id: number
  name: string
  order: number
  status: 'scored' | 'not_yet_audited'
  /** True when at least one of its criteria is implemented. */
  implemented: boolean
  value: number | null
  confidence: string | null
  criteria: CriterionReport[]
}

export interface RepositoryReport {
  repository_id: number
  repository_name: string
  scoring_run_id: number
  commit_sha: string
  audited_at: string
  scored_at: string
  global_score: number | null
  categories: CategoryReport[]
  /** Weighted risk of this scoring run, same rule as `ScoreHistoryPoint.risk`. */
  risk: SeverityRiskPoint[]
  risk_index: number
  /** Risk left once findings with no available fix are set aside; null for audits scored before fix tracking. */
  actionable_risk_index: number | null
}

export interface CategoryScorePoint {
  id: number
  name: string
  value: number | null
  implemented: boolean
}

/** Findings of one severity at a scoring run; `count` = OPEN and not FALSE_POSITIVE, `excluded` = the rest. */
export interface SeverityRiskPoint {
  severity: string
  weight: number
  count: number
  excluded: number
  /** Part of `excluded` accepted as WONT_FIX true positives: out of the risk, still in the score. */
  wont_fix: number
  /** Part of `count` with no fix available today: still in the risk. */
  blocked: number
  weighted: number
}

export interface ScoreHistoryPoint {
  scoring_run_id: number
  audit_id: number
  commit_sha: string
  scored_at: string
  global_score: number | null
  categories: CategoryScorePoint[]
  risk: SeverityRiskPoint[]
  risk_index: number
  /** Same as `RepositoryReport.actionable_risk_index`. */
  actionable_risk_index: number | null
}

export interface RoadmapItemRead {
  id: number
  improvement_task_id: number
  title: string
  description: string
  category_name: string
  criterion_name: string
  status: string
  priority: number
  estimated_effort: string | null
  estimated_impact: string | null
  promoted_at: string
  done_at: string | null
}

export interface EvidenceCandidate {
  id: number
  finding_id: number
  evidence_type: string
  content: string
  created_at: string
}

/** One category as sent to radar-online: never a criterion, finding or severity count. */
interface PublishedCategory {
  name: string
  order: number
  weight: number
  status: 'scored' | 'not_yet_audited'
  implemented: boolean
  value: number | null
  confidence: string | null
}

/** The v1 publication payload (radar_core.publication), exactly as it would be sent. */
export interface PublicationPayload {
  schema_version: number
  repository: { slug: string; display_name: string }
  commit_sha: string
  scored_at: string
  methodology_version: string
  global_score: number | null
  categories: PublishedCategory[]
}

export interface PublishPreview {
  /** The audit scored a modified working tree: radar-api refuses to publish it. */
  is_dirty: boolean
  payload: PublicationPayload
}

export interface PublishResult {
  report_url: string
}

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`/api${path}`, init)

  if (!response.ok) {
    let detail = response.statusText
    try {
      const body = (await response.json()) as { detail?: unknown }
      if (typeof body.detail === 'string') {
        detail = body.detail
      }
    } catch {
      // response body was not JSON; keep statusText
    }
    throw new ApiError(response.status, detail)
  }

  if (response.status === 204) {
    return undefined as T
  }
  return (await response.json()) as T
}

function writeHeaders(): HeadersInit {
  const apiKeyStore = useApiKeyStore()
  return {
    'Content-Type': 'application/json',
    'X-API-Key': apiKeyStore.apiKey,
  }
}

export function listRepositories(): Promise<RepositoryRead[]> {
  return request<RepositoryRead[]>('/repositories')
}

export function getRepositoryReport(
  repositoryId: number,
  scoringRunId?: number,
): Promise<RepositoryReport> {
  const query = scoringRunId !== undefined ? `?scoring_run_id=${scoringRunId}` : ''
  return request<RepositoryReport>(`/repositories/${repositoryId}/report${query}`)
}

/** One page of a criterion's findings, in report order, starting at `offset`. */
export function getCriterionFindings(
  repositoryId: number,
  criterionId: number,
  scoringRunId: number,
  offset: number,
): Promise<FindingReport[]> {
  return request<FindingReport[]>(
    `/repositories/${repositoryId}/report/criteria/${criterionId}/findings?scoring_run_id=${scoringRunId}&offset=${offset}`,
  )
}

export function getScoreHistory(repositoryId: number): Promise<ScoreHistoryPoint[]> {
  return request<ScoreHistoryPoint[]>(`/repositories/${repositoryId}/score-history`)
}

export function getRepositoryRoadmap(repositoryId: number): Promise<RoadmapItemRead[]> {
  return request<RoadmapItemRead[]>(`/repositories/${repositoryId}/roadmap`)
}

export function getRoadmapItemEvidenceCandidates(
  roadmapItemId: number,
): Promise<EvidenceCandidate[]> {
  return request<EvidenceCandidate[]>(`/roadmap-items/${roadmapItemId}/evidence-candidates`)
}

export function updateFindingVerdict(findingId: number, humanVerdict: string): Promise<void> {
  return request<void>(`/findings/${findingId}/verdict`, {
    method: 'PATCH',
    headers: writeHeaders(),
    body: JSON.stringify({ human_verdict: humanVerdict }),
  })
}

export function updateFindingNote(findingId: number, note: string): Promise<void> {
  return request<void>(`/findings/${findingId}/note`, {
    method: 'PATCH',
    headers: writeHeaders(),
    body: JSON.stringify({ verdict_note: note }),
  })
}

export function updateFindingStatus(findingId: number, status: string): Promise<void> {
  return request<void>(`/findings/${findingId}/status`, {
    method: 'PATCH',
    headers: writeHeaders(),
    body: JSON.stringify({ status }),
  })
}

export function updateRoadmapItemStatus(
  roadmapItemId: number,
  status: string,
  doneEvidenceId?: number,
): Promise<void> {
  const body: Record<string, unknown> = { status }
  if (doneEvidenceId !== undefined) {
    body.done_evidence_id = doneEvidenceId
  }
  return request<void>(`/roadmap-items/${roadmapItemId}/status`, {
    method: 'PATCH',
    headers: writeHeaders(),
    body: JSON.stringify(body),
  })
}

/** The exact payload publishing the latest scoring run would send to radar-online. */
export function getPublishPreview(repositoryId: number): Promise<PublishPreview> {
  return request<PublishPreview>(`/repositories/${repositoryId}/publish-preview`)
}

/** Publish the latest scoring run to radar-online; resolves to the public page URL. */
export function publishRepository(repositoryId: number): Promise<PublishResult> {
  return request<PublishResult>(`/repositories/${repositoryId}/publish`, {
    method: 'POST',
    headers: writeHeaders(),
  })
}
