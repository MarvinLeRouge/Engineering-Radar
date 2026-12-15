<!-- radar-dashboard/src/views/online/ReviewView.vue -->
<template>
  <div class="review">
    <h1 class="page-title review__title">Registration request</h1>
    <p v-if="!token" class="review__error" role="alert">
      This link is incomplete: open the whole link from the email.
    </p>
    <p v-else-if="loading" class="review__status" role="status">Loading...</p>
    <p v-else-if="answer" class="review__answer" role="status">{{ answer }}</p>
    <template v-else>
      <dl v-if="request" class="review__details">
        <dt>Display name</dt>
        <dd>{{ request.display_name }}</dd>
        <dt>Email</dt>
        <dd>{{ request.email }}</dd>
        <dt>Slug</dt>
        <dd>{{ request.slug }}</dd>
        <dt>Message</dt>
        <dd>{{ request.message ?? '(none)' }}</dd>
        <dt>Requested</dt>
        <dd>{{ new Date(request.created_at).toLocaleString() }}</dd>
      </dl>
      <p v-if="error" class="review__error" role="alert">{{ error }}</p>
      <div v-if="request" class="review__actions">
        <button
          type="button"
          class="button-primary review__action"
          :disabled="sending"
          @click="decide('accept')"
        >
          Accept
        </button>
        <button
          type="button"
          class="button-secondary review__action"
          :disabled="sending"
          @click="decide('refuse')"
        >
          Refuse
        </button>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { decideReview, lookupReview, type ReviewDecision, type ReviewRequest } from '@/api/online'
import { useEmailedToken } from '@/composables/useEmailedToken'

const token = useEmailedToken()
const request = ref<ReviewRequest | null>(null)
const loading = ref(Boolean(token))
const sending = ref(false)
const answer = ref<string | null>(null)
const error = ref<string | null>(null)

function message(caught: unknown): string {
  return caught instanceof Error ? caught.message : 'unexpected error'
}

// Looking the request up leaves the link usable; only a button press decides.
onMounted(async () => {
  if (!token) return
  try {
    request.value = await lookupReview(token)
  } catch (caught) {
    error.value = message(caught)
  } finally {
    loading.value = false
  }
})

async function decide(decision: ReviewDecision) {
  sending.value = true
  error.value = null
  try {
    answer.value = (await decideReview(token, decision)).detail
  } catch (caught) {
    error.value = message(caught)
  } finally {
    sending.value = false
  }
}
</script>

<style scoped>
.review {
  max-width: 40rem;
}

.review__title {
  margin-bottom: var(--space-6);
}

.review__status {
  color: var(--color-ink-soft);
}

.review__details {
  display: grid;
  grid-template-columns: max-content 1fr;
  gap: var(--space-2) var(--space-4);
  margin: 0 0 var(--space-6);
}

.review__details dt {
  font-size: var(--text-meta);
  font-weight: var(--weight-medium);
  color: var(--color-ink-soft);
}

.review__details dd {
  margin: 0;
  overflow-wrap: anywhere;
}

.review__answer {
  font-weight: var(--weight-medium);
  color: var(--text-success);
}

.review__error {
  margin-bottom: var(--space-4);
  color: var(--text-danger);
  font-weight: var(--weight-medium);
}

.review__actions {
  display: flex;
  gap: var(--space-3);
}

.review__action {
  padding: var(--space-3) var(--space-5);
}
</style>
