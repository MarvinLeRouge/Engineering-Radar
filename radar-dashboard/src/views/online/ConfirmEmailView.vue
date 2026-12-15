<!-- radar-dashboard/src/views/online/ConfirmEmailView.vue -->
<template>
  <div class="confirm-email">
    <h1 class="page-title confirm-email__title">Confirm your email address</h1>
    <p v-if="!token" class="confirm-email__error" role="alert">
      This link is incomplete: open the whole link from the email.
    </p>
    <p v-else-if="answer" class="confirm-email__answer" role="status">{{ answer }}</p>
    <template v-else>
      <p class="confirm-email__text">
        Press the button to confirm the address of your registration request. It is then sent to the
        admin for review.
      </p>
      <p v-if="error" class="confirm-email__error" role="alert">{{ error }}</p>
      <button
        type="button"
        class="button-primary confirm-email__submit"
        :disabled="sending"
        @click="confirm"
      >
        Confirm my address
      </button>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { confirmRegistration } from '@/api/online'
import { useEmailedToken } from '@/composables/useEmailedToken'

// Confirmation only on an explicit click: mail scanners that open the link confirm nothing.
const token = useEmailedToken()
const sending = ref(false)
const answer = ref<string | null>(null)
const error = ref<string | null>(null)

async function confirm() {
  sending.value = true
  error.value = null
  try {
    answer.value = (await confirmRegistration(token)).detail
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'unexpected error'
  } finally {
    sending.value = false
  }
}
</script>

<style scoped>
.confirm-email {
  max-width: 36rem;
}

.confirm-email__title {
  margin-bottom: var(--space-6);
}

.confirm-email__text {
  margin-bottom: var(--space-4);
}

.confirm-email__answer {
  font-weight: var(--weight-medium);
  color: var(--text-success);
}

.confirm-email__error {
  margin-bottom: var(--space-4);
  color: var(--text-danger);
  font-weight: var(--weight-medium);
}

.confirm-email__submit {
  padding: var(--space-3) var(--space-5);
}
</style>
