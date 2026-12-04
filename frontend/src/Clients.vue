<script setup lang="ts">
import {computed, nextTick, onMounted, ref} from 'vue'
import {api} from './model'
import type {Audit, Project, Client} from './model'

const emit = defineEmits<{inspection:[id:string]}>()
const blank = () => ({name:'', website:'', status:'Prospecto', notes:'', next_action:'', archived:false})
const entries = ref<Client[]>([])
const projects = ref<Project[]>([])
const selected = ref('')
const history = ref<Audit[]>([])
const historyProject = ref('')
const showArchived = ref(false)
const visible = computed(() => entries.value.filter(item => showArchived.value || !item.archived))
const detail = computed(() => entries.value.find(item => item.id === selected.value))
const heading = ref<HTMLElement>()
const editing = ref(false)
const form = ref(blank())
const error = ref('')
const pending = ref(false)
const states = ['Prospecto', 'Ativo', 'Encerrado']

async function run(operation: () => Promise<void>) {
  pending.value = true
  error.value = ''
  try { await operation() }
  catch (cause) { error.value = cause instanceof Error ? cause.message : 'Operação indisponível.' }
  finally { pending.value = false }
}

async function load() {
  entries.value = await api<Client[]>('/clients')
}

onMounted(() => run(load))

async function open(entry: Client) {
  await run(async () => {
    projects.value = await api<Project[]>('/clients/' + entry.id + '/projects')
    selected.value = entry.id
    history.value = []
    historyProject.value = ''
    await nextTick()
    heading.value?.focus()
  })
}

async function openHistory(id: string) {
  await run(async () => {
    history.value = await api<Audit[]>('/projects/' + id + '/audits')
    historyProject.value = id
  })
}

function edit(entry?: Client) {
  selected.value = entry?.id ?? ''
  form.value = entry ? {name:entry.name, website:entry.website, status:entry.status, notes:entry.notes, next_action:entry.next_action, archived:entry.archived ?? false} : blank()
  editing.value = true
}

async function save() {
  await run(async () => {
    const saved = await api<Client>(selected.value ? '/clients/'+selected.value : '/clients', {
      method:selected.value ? 'PUT' : 'POST', body:JSON.stringify(form.value),
    })
    editing.value = false
    await load()
    await open(saved)
  })
}

async function remove() {
  if (!window.confirm('Excluir o registro local deste cliente? Os projetos vinculados ficarão sem cliente.')) return
  await run(async () => {
    await api('/clients/'+selected.value, {method:'DELETE'})
    editing.value = false
    selected.value = ''
    await load()
  })
}
</script>

<template>
  <div class="studio">
    <p v-if="error" role="alert" class="notice issue">{{ error }}</p>
    <header class="studio-title"><h1>Clientes</h1><button v-if="!editing" class="primary" @click="edit()">Novo cliente</button></header>
    <form v-if="editing" class="panel studio-form" @submit.prevent="save">
      <div class="studio-form-grid">
        <label>Nome do negócio<input v-model.trim="form.name" required maxlength="120"></label>
        <label>Website do cliente<input v-model.trim="form.website" type="url" maxlength="2048"></label>
        <label>Estado do relacionamento<select v-model="form.status"><option v-for="item in states" :key="item">{{ item }}</option></select></label>
        <label>Próxima ação<input v-model.trim="form.next_action" maxlength="1000"></label>
      </div>
      <label>Observações<textarea v-model="form.notes" maxlength="4000"></textarea></label>
      <label v-if="selected"><input v-model="form.archived" type="checkbox"> Arquivar cliente</label>
      <div class="studio-actions"><button class="primary" :disabled="pending">Salvar cliente</button><button type="button" @click="editing=false">Voltar</button>
        <button v-if="selected" type="button" :disabled="pending" @click="remove">Excluir cliente</button></div>
    </form>
    <section v-else-if="detail" class="panel studio-section">
      <div class="studio-actions"><button @click="selected=''">Todos os clientes</button><button @click="edit(detail)">Editar cliente</button></div>
      <h2 ref="heading" tabindex="-1">{{ detail.name }}</h2>
      <p>{{ detail.status }}<template v-if="detail.archived"> · Arquivado</template></p>
      <p v-if="detail.website">{{ detail.website }}</p>
      <dl class="studio-summary"><div><dt>Próxima ação</dt><dd>{{ detail.next_action || '—' }}</dd></div><div><dt>Observações</dt><dd>{{ detail.notes || '—' }}</dd></div></dl>
      <h3>Projetos vinculados</h3>
      <p v-if="!projects.length" class="empty">Vincule este cliente ao editar um projeto.</p>
      <button v-for="item in projects" :key="item.id" class="history-row" :disabled="pending" :aria-pressed="historyProject===item.id" @click="openHistory(item.id)">
        <span><strong>{{ item.name }}</strong><small>{{ item.url }}</small></span><small>Ver auditorias</small>
      </button>
      <template v-if="historyProject">
        <h3>Histórico de auditorias</h3>
        <p v-if="!history.length" class="empty">Nenhuma sessão neste projeto.</p>
        <button v-for="audit in history" :key="audit.id" class="history-row" @click="emit('inspection', audit.id)">
          <span><strong>{{ new Date(audit.created).toLocaleString('pt-BR') }}</strong><small>{{ audit.url }}</small></span><small>{{ audit.status }}</small>
        </button>
      </template>
    </section>
    <section v-else class="panel studio-index">
      <label><input v-model="showArchived" type="checkbox"> Incluir arquivados</label>
      <p v-if="!visible.length" class="empty">Cadastre um negócio e vincule seus websites ao editar os projetos.</p>
      <button v-for="item in visible" :key="item.id" class="history-row" :disabled="pending" @click="open(item)"><span><strong>{{ item.name }}</strong><small>{{ item.website }}</small></span><small>{{ item.archived ? 'Arquivado' : item.status }}</small></button>
    </section>
  </div>
</template>
