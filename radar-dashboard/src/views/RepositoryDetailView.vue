<!-- radar-dashboard/src/views/RepositoryDetailView.vue -->
<template>
  <div class="repository-detail-view">
    <nav class="repository-detail-view__tabs">
      <button type="button" :class="{ active: tab === 'report' }" @click="showLatestReport">
        Report
      </button>
      <button type="button" :class="{ active: tab === 'roadmap' }" @click="tab = 'roadmap'">
        Roadmap
      </button>
      <button type="button" :class="{ active: tab === 'trends' }" @click="showTrends">
        Trends
      </button>
    </nav>

    <p v-if="repositoryId === null" class="repository-detail-view__error">repository not found</p>
    <section v-else-if="tab === 'report'">
      <p v-if="store.reportLoading && !store.report" class="repository-detail-view__status">
        Loading...
      </p>
      <p v-else-if="store.reportError" class="repository-detail-view__error">
        {{ store.reportError }}
      </p>
      <template v-else-if="store.report">
        <h1 class="page-title repository-detail-view__title">
          <span>{{ store.report.repository_name }}</span>
          <ScoreGauge
            class="repository-detail-view__global-score"
            :value="store.report.global_score"
            :status="store.report.global_score === null ? 'not_yet_audited' : 'scored'"
          />
        </h1>
        <div class="repository-detail-view__meta">
          <p class="repository-detail-view__scored-at">
            Scored on {{ formatScoredAt(store.report.scored_at) }}
            <span v-if="activeScoringRunId === null">(latest)</span>
          </p>
          <!-- Publishing always sends the latest run, so only the latest report offers it. -->
          <PublishReportDialog
            v-if="activeScoringRunId === null"
            :repository-id="store.report.repository_id"
          />
        </div>
        <RiskBar
          :risk="store.report.risk"
          :risk-index="store.report.risk_index"
          :actionable-risk-index="store.report.actionable_risk_index"
        />
        <ReportSeveritySummary :categories="store.report.categories" />
        <div v-for="category in store.report.categories" :key="category.id" class="category">
          <h2 class="category__heading">
            <span class="category__name">{{ category.name }}</span>
            <ScoreGauge
              v-if="category.implemented !== false"
              :value="category.value"
              :status="category.status"
            />
            <span v-else data-testid="not-implemented" class="not-implemented">{{
              NOT_IMPLEMENTED
            }}</span>
          </h2>
          <template v-if="category.implemented !== false">
            <div v-for="criterion in category.criteria" :key="criterion.id" class="criterion">
              <h3 :id="`criterion-${criterion.id}`" class="criterion__heading">
                <span class="criterion__name">{{ criterion.name }}</span>
                <ScoreGauge
                  v-if="criterion.implemented !== false"
                  :value="criterion.value"
                  :status="criterion.status"
                  :na-reason="criterion.na_reason"
                />
                <span v-else data-testid="not-implemented" class="not-implemented">{{
                  NOT_IMPLEMENTED
                }}</span>
              </h3>
              <p
                v-if="criterion.measured_host && criterion.measured_at"
                data-testid="live-measurement"
                class="criterion__measurement"
              >
                Measured on {{ criterion.measured_host }},
                {{ formatScoredAt(criterion.measured_at) }}
              </p>
              <CriterionFindings
                v-if="criterion.implemented !== false"
                :criterion="criterion"
                :repository-id="store.report.repository_id"
                :scoring-run-id="store.report.scoring_run_id"
                @updated="refetchReport(activeScoringRunId ?? undefined)"
              />
            </div>
          </template>
          <details v-else data-testid="planned-criteria" class="category__planned">
            <summary>Planned criteria ({{ category.criteria.length }})</summary>
            <ul>
              <li v-for="criterion in category.criteria" :key="criterion.id">
                {{ criterion.name }}
              </li>
            </ul>
          </details>
        </div>
      </template>
    </section>

    <section v-else-if="tab === 'roadmap'">
      <a
        v-if="store.roadmap.length > 0"
        href="#"
        class="repository-detail-view__roadmap-export"
        @click.prevent="exportRoadmapAsMarkdown"
      >
        Export as md
      </a>
      <p
        v-if="store.roadmapLoading && !store.roadmap.length"
        class="repository-detail-view__status"
      >
        Loading...
      </p>
      <p v-else-if="store.roadmapError" class="repository-detail-view__error">
        {{ store.roadmapError }}
      </p>
      <p v-else-if="store.roadmap.length === 0" class="repository-detail-view__status">
        No roadmap items yet.
      </p>
      <ul v-else class="repository-detail-view__roadmap-list">
        <RoadmapItemRow
          v-for="item in store.roadmap"
          :key="item.id"
          :item="item"
          @updated="refetchRoadmap"
        />
      </ul>
    </section>

    <section v-else>
      <p
        v-if="store.scoreHistoryLoading && !store.scoreHistory.length"
        class="repository-detail-view__status"
      >
        Loading...
      </p>
      <p v-else-if="store.scoreHistoryError" class="repository-detail-view__error">
        {{ store.scoreHistoryError }}
      </p>
      <template v-else>
        <ScoreHistoryChart :points="store.scoreHistory" @select-point="showHistoricalReport" />
        <RiskHistoryChart
          v-if="store.scoreHistory.length > 1"
          :points="store.scoreHistory"
          @select-point="showHistoricalReport"
        />
      </template>
    </section>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ScoreGauge from '@/components/ScoreGauge.vue'
import CriterionFindings from '@/components/CriterionFindings.vue'
import ReportSeveritySummary from '@/components/ReportSeveritySummary.vue'
import PublishReportDialog from '@/components/PublishReportDialog.vue'
import RiskBar from '@/components/RiskBar.vue'
import RoadmapItemRow from '@/components/RoadmapItemRow.vue'
import ScoreHistoryChart from '@/components/ScoreHistoryChart.vue'
import RiskHistoryChart from '@/components/RiskHistoryChart.vue'
import { useRepositoriesStore } from '@/stores/repositories'
import { extractRepositoryId } from '@/utils/slugify'
import { downloadRoadmapMarkdown } from '@/utils/roadmapMarkdown'

const route = useRoute()
const router = useRouter()
const store = useRepositoriesStore()
const tab = ref<'report' | 'roadmap' | 'trends'>('report')
const NOT_IMPLEMENTED = 'Not implemented yet'

const repositoryId = extractRepositoryId(route.params.idSlug as string)
const activeScoringRunId = ref<number | null>(null)

function formatScoredAt(scoredAt: string): string {
  return new Date(scoredAt).toLocaleDateString()
}

function refetchReport(scoringRunId?: number): void {
  if (repositoryId !== null) {
    store.fetchReport(repositoryId, scoringRunId)
  }
}

function refetchRoadmap(): void {
  if (repositoryId !== null) {
    store.fetchRoadmap(repositoryId)
  }
}

function exportRoadmapAsMarkdown(): void {
  downloadRoadmapMarkdown(store.roadmap)
}

function showLatestReport(): void {
  tab.value = 'report'
  activeScoringRunId.value = null
  refetchReport()
  router.replace({ query: {} })
}

function showHistoricalReport(scoringRunId: number): void {
  tab.value = 'report'
  activeScoringRunId.value = scoringRunId
  refetchReport(scoringRunId)
  router.replace({ query: { scoringRun: String(scoringRunId) } })
}

function showTrends(): void {
  tab.value = 'trends'
  if (repositoryId !== null) {
    store.fetchScoreHistory(repositoryId)
  }
}

onMounted(() => {
  const scoringRunFromUrl = Number(route.query.scoringRun)
  const validScoringRun = Number.isInteger(scoringRunFromUrl) ? scoringRunFromUrl : undefined
  activeScoringRunId.value = validScoringRun ?? null
  refetchReport(validScoringRun)
  refetchRoadmap()
})
</script>

<style scoped>
.not-implemented {
  padding: var(--space-1) var(--space-2);
  border: 1px dashed var(--color-border-strong);
  border-radius: var(--radius-sm);
  font-size: var(--text-meta);
  font-weight: var(--weight-medium);
  color: var(--color-ink-faint);
  white-space: nowrap;
}

.category__planned {
  font-size: var(--text-meta);
  color: var(--color-ink-soft);
}

.category__planned summary {
  cursor: pointer;
  color: var(--color-ink-soft);
}

.category__planned ul {
  margin-top: var(--space-2);
  padding-left: var(--space-5);
  color: var(--color-ink-faint);
}

.repository-detail-view__tabs {
  display: flex;
  gap: var(--space-5);
  margin-bottom: var(--space-6);
  border-bottom: 1px solid var(--color-border);
}

.repository-detail-view__tabs button {
  appearance: none;
  background: none;
  border: none;
  padding: var(--space-3) var(--space-1);
  margin-bottom: -1px;
  font-size: var(--text-body);
  font-weight: var(--weight-medium);
  color: var(--color-ink-soft);
  border-bottom: 2px solid transparent;
  cursor: pointer;
}

.repository-detail-view__tabs button.active {
  color: var(--color-ink);
  font-weight: var(--weight-semibold);
  border-bottom-color: var(--color-accent);
}

.repository-detail-view__status {
  color: var(--color-ink-soft);
}

.repository-detail-view__error {
  color: var(--text-danger);
  font-weight: var(--weight-medium);
}

.repository-detail-view__title {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  margin-bottom: var(--space-2);
}

.repository-detail-view__global-score {
  min-width: 4rem;
  padding: var(--space-1) var(--space-3);
  font-size: var(--text-subtitle);
}

.repository-detail-view__meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: var(--space-3);
  margin-bottom: var(--space-6);
}

.repository-detail-view__scored-at {
  font-size: var(--text-meta);
  color: var(--color-ink-soft);
}

.category {
  margin-top: var(--space-7);
}

.category:first-of-type {
  margin-top: 0;
}

.category__heading {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  font-size: var(--text-title);
  font-weight: var(--weight-semibold);
  line-height: var(--leading-tight);
  padding-bottom: var(--space-2);
  margin-bottom: var(--space-4);
  border-bottom: 1px solid var(--color-border);
}

.category__name {
  flex: 1;
}

.criterion {
  margin-left: var(--space-5);
  padding-left: var(--space-4);
  margin-top: var(--space-5);
  border-left: 1px solid var(--color-border);
}

.criterion:first-of-type {
  margin-top: 0;
}

.criterion__heading {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  font-size: var(--text-subtitle);
  font-weight: var(--weight-medium);
  color: var(--color-ink-soft);
  margin-bottom: var(--space-3);
}

.criterion__name {
  flex: 1;
}

.criterion__measurement {
  margin-bottom: var(--space-3);
  font-size: var(--text-meta);
  color: var(--color-ink-soft);
  overflow-wrap: anywhere;
}

.repository-detail-view__roadmap-export {
  display: inline-block;
  margin-bottom: var(--space-4);
  color: var(--color-accent);
  font-weight: var(--weight-medium);
}

.repository-detail-view__roadmap-list {
  list-style: none;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}
</style>
