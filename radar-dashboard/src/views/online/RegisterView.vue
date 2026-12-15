<!-- radar-dashboard/src/views/online/RegisterView.vue -->
<template>
  <div class="register">
    <h1 class="page-title register__title">Request an account</h1>
    <p v-if="answer" class="register__answer" role="status">{{ answer }}</p>
    <form v-else class="register__form" @submit.prevent="submit">
      <label class="register__field">
        <span class="register__label">Email</span>
        <input
          v-model="email"
          name="email"
          type="email"
          required
          maxlength="254"
          autocomplete="email"
          class="register__input"
        />
      </label>
      <label class="register__field">
        <span class="register__label">Display name</span>
        <input
          v-model="displayName"
          name="display_name"
          required
          maxlength="100"
          autocomplete="name"
          class="register__input"
        />
      </label>
      <label class="register__field">
        <span class="register__label">Public slug (your page: /u/your-slug)</span>
        <input
          v-model="slug"
          name="slug"
          required
          maxlength="64"
          pattern="[a-z0-9-]+"
          title="Lowercase letters, digits and hyphens"
          class="register__input"
        />
      </label>
      <label class="register__field">
        <span class="register__label">Message for the reviewer (optional)</span>
        <textarea
          v-model="message"
          name="message"
          maxlength="1000"
          rows="4"
          class="register__input"
        ></textarea>
      </label>
      <!-- Honeypot: off screen and out of the tab order, so only a bot fills it. -->
      <div class="register__trap" aria-hidden="true">
        <label>
          Website
          <input v-model="website" name="website" tabindex="-1" autocomplete="off" />
        </label>
      </div>
      <p class="register__privacy">
        Privacy: your email address, display name and message are only used to review the request
        and to send you the links of your account. Your display name and slug are public once you
        publish. Deleting your account removes all of it.
      </p>
      <p v-if="error" class="register__error" role="alert">{{ error }}</p>
      <button type="submit" class="button-primary register__submit" :disabled="sending">
        {{ sending ? 'Sending...' : 'Send the request' }}
      </button>
    </form>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { requestRegistration } from '@/api/online'

const email = ref('')
const displayName = ref('')
const slug = ref('')
const message = ref('')
const website = ref('')
const sending = ref(false)
const answer = ref<string | null>(null)
const error = ref<string | null>(null)

async function submit() {
  sending.value = true
  error.value = null
  try {
    const result = await requestRegistration({
      email: email.value,
      display_name: displayName.value,
      slug: slug.value,
      message: message.value.trim() || null,
      website: website.value,
    })
    answer.value = result.detail
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'unexpected error'
  } finally {
    sending.value = false
  }
}
</script>

<style scoped>
.register {
  max-width: 36rem;
}

.register__title {
  margin-bottom: var(--space-6);
}

.register__form {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.register__field {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}

.register__label {
  font-size: var(--text-meta);
  font-weight: var(--weight-medium);
  color: var(--color-ink-soft);
}

.register__input {
  padding: var(--space-3);
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  font: inherit;
}

.register__trap {
  position: absolute;
  left: -10000px;
  width: 1px;
  height: 1px;
  overflow: hidden;
}

.register__privacy {
  font-size: var(--text-meta);
  color: var(--color-ink-soft);
}

.register__answer {
  font-weight: var(--weight-medium);
  color: var(--text-success);
}

.register__error {
  color: var(--text-danger);
  font-weight: var(--weight-medium);
}

.register__submit {
  align-self: flex-start;
  padding: var(--space-3) var(--space-5);
}

.register__submit:disabled {
  opacity: 0.6;
  cursor: default;
}
</style>
