<script setup lang="ts">
import {computed, nextTick, onMounted, onUnmounted, ref, watch} from 'vue'
import {ArrowRight, FolderPlus, Globe2} from '@lucide/vue'
import {active, api, downloadFile} from './model'
import type {Audit, Client, Comparison, Project, Task} from './model'

const emit = defineEmits<{inspection: [id: string]; report: [id: string, before: string]}>()
const projects = ref<Project[]>([])
const moreProjects = ref(false)
const moreSessions = ref(false)
const moreTasks = ref(false)
const projectQuery = ref('')
const projectFilter = ref('')
const sessionFilter = ref('')
const pageFilter = ref('')
const pageNumber = ref(0)
const pageSize = 20
const project = ref<Project>()
const clients = ref<Client[]>([])
const sessions = ref<Audit[]>([])
const audit = ref<Audit>()
const tasks = ref<Task[]>([])
const heading = ref<HTMLElement>()
const edit = ref(false)
const panel = ref('Sessões')
const tabs = ['Sessões', 'Website Explorer', 'Evidências', 'Plano', 'Evolução']
const empty = () => ({name:'', url:'', objectives:'', notes:'', max_pages:100, max_depth:3, archived:false, client_id:null as string | null})
const form = ref(empty())
const authorized = ref(false)
const pending = ref(false)
const error = ref('')
const status = ref('')
const pickedPage = ref(0)
const category = ref('')
const search = ref('')
const mapView = ref(false)
const prior = ref('')
const change = ref<Comparison>()
const plans = ['Planejado', 'Em andamento', 'Aguardando verificação'] as const
const priorities = ['Alta','Média','Baixa'] as const
const taskPriority = ref('')
const taskGrouping = ref('category')
const taskStates = ref('')
const checklistLabels = [['source','Localizei a origem no código'], ['implementation','Revisei a mudança'], ['tests','Testei a mudança']] as const
const taskGroups = computed(() => {
  const groups = new Map<string, Task[]>()
  for (const task of tasks.value) {
    if ((taskPriority.value && task.priority !== taskPriority.value)
        || (taskStates.value && task.status !== taskStates.value)
        || !matches(task.finding.title + ' ' + task.finding.category + ' ' + task.page + ' ' + task.notes)) continue
    const key = taskGrouping.value === 'priority' ? task.priority : task.finding.category
    const group = groups.get(key) ?? []
    group.push(task)
    groups.set(key, group)
  }
  return [...groups]
})

function toggleChecklist(task: Task, key: typeof checklistLabels[number][0], event: Event) {
  const target = event.target
  if (!(target instanceof HTMLInputElement)) return
  task.checklist = {...(task.checklist ?? {source:false, implementation:false, tests:false}), [key]:target.checked}
}

const pageRows = computed(() => audit.value?.result?.pages ?? [])
const selectedPage = computed(() => pageRows.value[pickedPage.value])
const observations = computed(() => selectedPage.value?.result?.findings ?? [])
const analysisTime = computed(() => {
  const date = selectedPage.value?.result?.metadata.analyzed_at
  return date ? stamp(date) : '—'
})
const inspected = computed(() => observations.value.map((finding, index) => ({finding,index})).filter(
  ({finding}) => (!category.value || finding.category === category.value)
    && matches(finding.title + ' ' + finding.rule + ' ' + finding.evidence),
))
const pages = computed(() => pageRows.value.map((page,index) => ({page,index})).filter(
  ({page}) => matches(page.url + ' ' + (page.result?.metadata.title ?? ''))
    && (!pageFilter.value || (pageFilter.value === 'unavailable' ? !page.result
      : Math.floor((page.result?.metadata.status ?? 0) / 100).toString() === pageFilter.value)),
))
const visiblePages = computed(() => pages.value.slice(pageNumber.value * pageSize, (pageNumber.value + 1) * pageSize))
const visibleProjects = computed(() => projects.value.filter(item =>
  (!projectFilter.value || item.archived === (projectFilter.value === 'archived'))
  && (item.name + ' ' + item.url).toLocaleLowerCase().includes(projectQuery.value.toLocaleLowerCase()),
))
const visibleSessions = computed(() => sessions.value.filter(item => !sessionFilter.value || item.status === sessionFilter.value))
const coverage = computed(() => pageRows.value.filter(page => page.result).length)
watch([search, pageFilter], () => { pageNumber.value = 0 })
const last = computed(() => sessions.value.find(session => session.status.startsWith('Concluído')))
const path = computed(() => '/projects/' + project.value?.id)
const oldSessions = computed(() => sessions.value.filter(item => item.status.startsWith('Concluído')
  && item.url === audit.value?.url && item.created < audit.value.created))
const groups = [['resolved','Resolvidos'], ['new','Novos'], ['persistent','Persistentes'],
  ['changed','Alterados'], ['regressed','Regredidos'], ['missing','Inconclusivos']] as const
let timer: ReturnType<typeof setTimeout> | undefined
let stopped = false

function matches(value: string) { return value.toLowerCase().includes(search.value.toLowerCase()) }
function stamp(value: string) { return new Date(value).toLocaleString('pt-BR') }
function shortUrl(value: string) { return new URL(value).pathname }

async function run(action: () => Promise<void>) {
  pending.value = true
  error.value = ''
  status.value = ''
  try { await action() }
  catch (cause) { error.value = cause instanceof Error ? cause.message : 'A operação falhou.' }
  finally { pending.value = false }
}

async function loadProjects(append = false) {
  const offset = append ? projects.value.length : 0
  const items = await api<Project[]>('/projects?offset=' + offset)
  projects.value = append ? [...projects.value, ...items.filter(item => !projects.value.some(old => old.id === item.id))] : items
  moreProjects.value = items.length === 50
}

async function loadOlder<T extends {id: string}>(kind: string, current: T[], size: number) {
  const items = await api<T[]>(path.value + '/' + kind + '?offset=' + current.length)
  return {items: [...current, ...items.filter(item => !current.some(old => old.id === item.id))], more: items.length === size}
}

async function moreHistory() {
  const next = await loadOlder('audits', sessions.value, 50)
  sessions.value = next.items
  moreSessions.value = next.more
  if (!prior.value) prior.value = oldSessions.value[0]?.id ?? ''
}

async function morePlan() {
  const next = await loadOlder('tasks', tasks.value, 100)
  tasks.value = next.items
  moreTasks.value = next.more
}
onMounted(() => run(async () => {
  await loadProjects()
  clients.value = await api<Client[]>('/clients')
}))
onUnmounted(() => { stopped = true; clearTimeout(timer) })

async function openProject(item: Project) {
  clearTimeout(timer)
  project.value = item
  edit.value = false
  authorized.value = false
  audit.value = undefined
  panel.value = 'Sessões'
  sessionFilter.value = ''
  await reloadWorkspace()
  const current = sessions.value.find(entry => active.includes(entry.status)) ?? last.value
  if (current) await openSession(current.id)
  await nextTick()
  heading.value?.focus()
}

async function reloadWorkspace() {
  const [history, plan] = await Promise.all([
    api<Audit[]>(path.value + '/audits'), api<Task[]>(path.value + '/tasks'),
  ])
  sessions.value = history
  tasks.value = plan
  moreSessions.value = history.length === 50
  moreTasks.value = plan.length === 100
}

function editProject() {
  if (project.value) {
    const {id: _id, ...values} = project.value
    form.value = {...values}
  } else form.value = empty()
  edit.value = true
}

async function saveProject() {
  await run(async () => {
    const saved = await api<Project>(project.value ? path.value : '/projects', {
      method:project.value ? 'PUT' : 'POST', body:JSON.stringify(form.value),
    })
    await loadProjects()
    await openProject(saved)
    status.value = 'Projeto salvo.'
  })
}

async function openSession(id: string) {
  clearTimeout(timer)
  audit.value = await api<Audit>('/audits/' + id)
  pickedPage.value = 0
  pageNumber.value = 0
  prior.value = oldSessions.value[0]?.id ?? ''
  change.value = undefined
  if (active.includes(audit.value.status)) timer = setTimeout(() => void poll(id), 500)
}

async function poll(id: string) {
  if (stopped || audit.value?.id !== id) return
  try {
    const result = await api<Audit>('/audits/' + id)
    if (stopped || audit.value?.id !== id) return
    audit.value = result
    if (active.includes(result.status)) timer = setTimeout(() => void poll(id), 500)
    else {
      await reloadWorkspace()
      prior.value = oldSessions.value[0]?.id ?? ''
    }
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : 'O progresso está indisponível.'
    if (!stopped && audit.value?.id === id) timer = setTimeout(() => void poll(id), 1500)
  }
}

async function crawl() {
  await run(async () => {
    const started = await api<Audit>(path.value + '/audits', {
      method:'POST', body:JSON.stringify({authorized:authorized.value}),
    })
    authorized.value = false
    await reloadWorkspace()
    await openSession(started.id)
  })
}

async function addTask(index: number) {
  await run(async () => {
    await api<Task>(path.value + '/tasks', {
      method:'POST', body:JSON.stringify({audit_id:audit.value?.id, page:pickedPage.value, finding:index}),
    })
    await reloadWorkspace()
    status.value = 'Tarefa adicionada ao plano.'
  })
}

async function saveTask(task: Task) {
  await run(async () => {
    const {status: state, priority, notes, impact, effort, checklist} = task
    await api(path.value + '/tasks/' + task.id, {method:'PUT', body:JSON.stringify({status:state, priority, notes, impact, effort, checklist:checklist ?? null})})
    status.value = 'Tarefa salva.'
  })
}

async function verify(task: Task) {
  await run(async () => {
    const updated = await api<Task>(path.value + '/tasks/' + task.id + '/verification?'
      + new URLSearchParams({after:audit.value?.id ?? ''}), {method:'POST'})
    task.verification = updated.verification
  })
}

async function action(task: Task, copy = false) {
  await run(async () => {
    const blob = await api<Blob>(path.value + '/tasks/' + task.id + '/action')
    if (copy) {
      await navigator.clipboard.writeText(await blob.text())
      status.value = 'Prompt copiado.'
    } else downloadFile(blob, 'sitelab-task.md')
  })
}

async function compareSessions() {
  await run(async () => {
    change.value = await api<Comparison>('/comparison?' + new URLSearchParams({
      before:prior.value, after:audit.value?.id ?? '',
    }))
  })
}

function switchPanel(tab: string) {
  panel.value = tab
  search.value = ''
  category.value = ''
  pageFilter.value = ''
}
</script>

<template>
  <div class="studio">
    <p v-if="error" class="notice issue" role="alert">{{ error }}</p>
    <p v-if="status" class="notice good" role="status">{{ status }}</p>
    <header class="studio-title">
      <div>
        <button v-if="project" class="quiet" @click="project=undefined; edit=false; audit=undefined">← Todos os projetos</button>
        <p class="eyebrow">{{ project ? (project.archived ? 'Projeto arquivado' : 'Workspace do website') : 'Web Intelligence Studio' }}</p>
        <h1 ref="heading" tabindex="-1">{{ project?.name ?? 'Projetos' }}</h1>
        <p v-if="project" class="scope-url">{{ project.url }}</p>
      </div>
      <button v-if="!edit" :class="{primary:!project}" @click="editProject"><FolderPlus :size="17"/>{{ project ? 'Editar projeto' : 'Novo projeto' }}</button>
    </header>

    <form v-if="edit" class="panel studio-form" @submit.prevent="saveProject">
      <label>Nome do projeto<input v-model.trim="form.name" required maxlength="120"></label>
      <label>Endereço autorizado<input v-model.trim="form.url" type="url" required maxlength="2048" placeholder="https://seu-site.com.br/"></label>
      <p>Somente a origem e os caminhos abaixo deste endereço entram no rastreamento.</p>
      <div class="studio-form-grid">
        <label>Limite de páginas<input v-model.number="form.max_pages" type="number" required min="1" max="100"></label>
        <label>Profundidade máxima<input v-model.number="form.max_depth" type="number" required min="0" max="5"></label>
        <label>Objetivos<textarea v-model="form.objectives" maxlength="2000"></textarea></label>
        <label>Observações<textarea v-model="form.notes" maxlength="4000"></textarea></label>
      </div>
      <label>Cliente<select v-model="form.client_id"><option :value="null">Sem cliente</option><option v-for="client in clients" :key="client.id" :value="client.id">{{ client.name }}</option></select></label>
      <label v-if="project"><input v-model="form.archived" type="checkbox"> Arquivar projeto</label>
      <div class="studio-actions"><button class="primary" :disabled="pending">Salvar projeto</button><button type="button" @click="edit=false">Cancelar</button></div>
    </form>

    <section v-if="!project && !edit" class="panel studio-index">
      <h2>Websites acompanhados</h2>
      <div v-if="projects.length" class="studio-form-grid">
        <label>Buscar nos projetos carregados<input v-model.trim="projectQuery" type="search"></label>
        <label>Estado do projeto<select v-model="projectFilter"><option value="">Todos</option><option value="active">Ativos</option><option value="archived">Arquivados</option></select></label>
      </div>
      <p v-if="!projects.length" class="empty">Crie um projeto para definir o escopo e acompanhar auditorias, evidências e melhorias.</p>
      <button v-for="item in visibleProjects" :key="item.id" class="history-row" :disabled="pending" @click="run(() => openProject(item))">
        <Globe2 :size="18"/><span><strong>{{ item.name }}</strong><small>{{ item.url }}</small></span>
        <small v-if="item.archived">Arquivado</small><ArrowRight :size="17"/>
      </button>
      <p v-if="projects.length && !visibleProjects.length" class="empty">Nenhum projeto corresponde aos filtros nos registros carregados.</p>
      <button v-if="moreProjects" :disabled="pending" @click="run(() => loadProjects(true))">Carregar mais projetos</button>
    </section>

    <template v-if="project && !edit">
      <dl class="studio-summary">
        <div><dt>Última sessão</dt><dd>{{ last ? stamp(last.created) : '—' }}</dd></div>
        <div><dt>Páginas na sessão selecionada</dt><dd>{{ audit?.result?.pages?.length ?? '—' }}</dd></div>
        <div><dt>Tarefas carregadas</dt><dd>{{ tasks.length }}</dd></div>
      </dl>
      <div class="studio-tabs" role="group" aria-label="Áreas do projeto">
        <button v-for="tab in tabs" :key="tab" :aria-pressed="panel===tab" @click="switchPanel(tab)">{{ tab }}</button>
      </div>

      <section v-if="panel==='Sessões'" class="panel studio-section">
        <div class="section-head"><h2>Sessões de auditoria</h2><button :disabled="pending" @click="run(async () => downloadFile(await api<Blob>(path+'/export'), 'sitelab-project.json'))">Exportar projeto</button></div>
        <details v-if="project.objectives || project.notes" class="subsection"><summary>Objetivos e observações</summary><p>{{ project.objectives }}</p><p>{{ project.notes }}</p></details>
        <form v-if="!project.archived" class="studio-form" @submit.prevent="crawl">
          <label><input v-model="authorized" type="checkbox" required> Tenho autorização para auditar este escopo</label>
          <button class="primary" :disabled="pending || (!!audit && active.includes(audit.status))">Iniciar auditoria do projeto <ArrowRight :size="16"/></button>
        </form>
        <p v-if="!sessions.length" class="empty">A primeira auditoria aparecerá aqui.</p>
        <label v-if="sessions.length">Estado da sessão<select v-model="sessionFilter"><option value="">Todos</option><option v-for="item in [...new Set(sessions.map(session => session.status))]" :key="item">{{ item }}</option></select></label>
        <button v-for="session in visibleSessions" :key="session.id" class="history-row" :aria-pressed="audit?.id===session.id" :disabled="pending" @click="run(() => openSession(session.id))">
          <Globe2 :size="17"/><span><strong>{{ stamp(session.created) }}</strong><small>{{ session.url }}</small></span><span>{{ session.id===audit?.id ? audit.status : session.status }}</span>
        </button>
        <p v-if="sessions.length && !visibleSessions.length" class="empty">Nenhuma sessão carregada corresponde ao filtro.</p>
        <button v-if="moreSessions" :disabled="pending" @click="run(moreHistory)">Carregar sessões anteriores</button>
        <template v-if="audit">
          <p role="status">{{ audit.status }} <template v-if="audit.progress">· {{ audit.progress.pages }} páginas registradas · {{ audit.progress.queued }} na fila</template></p>
          <p v-if="audit.error" class="notice issue">{{ audit.error }}</p>
          <div class="studio-actions">
            <button v-if="active.includes(audit.status)" :disabled="pending" @click="run(async () => { await api('/audits/'+audit?.id+'/cancel', {method:'POST'}); if (audit) await openSession(audit.id) })">Cancelar sessão</button>
            <template v-if="audit.result">
              <button @click="switchPanel('Website Explorer')">Abrir páginas</button>
              <button @click="emit('inspection', audit.id)">Abrir auditoria e Lighthouse</button>
              <button @click="emit('report', audit.id, '')">Preparar relatório</button>
            </template>
          </div>
        </template>
      </section>

      <section v-else-if="panel==='Website Explorer'" class="panel studio-section">
        <div class="section-head"><h2>Website Explorer</h2><button :aria-pressed="mapView" @click="mapView=!mapView">{{ mapView ? 'Exibir tabela' : 'Exibir mapa' }}</button></div>
        <div class="studio-form-grid">
          <label>Buscar página<input v-model.trim="search" type="search"></label>
          <label>Resposta HTTP<select v-model="pageFilter"><option value="">Todas</option><option value="2">2xx</option><option value="3">3xx</option><option value="4">4xx</option><option value="5">5xx</option><option value="unavailable">Sem observação</option></select></label>
        </div>
        <p v-if="audit?.result" role="status">{{ coverage }} com evidência de {{ pageRows.length }} páginas registradas<span v-if="audit.result.limits?.length"> · Cobertura parcial</span></p>
        <p v-if="!pages.length" class="empty">Nenhuma página disponível nesta seleção.</p>
        <ul v-if="audit?.result?.limits?.length" class="notice"><li v-for="limit in audit.result.limits" :key="limit">{{ limit }}</li></ul>
        <ul v-if="mapView" class="site-map">
          <li v-for="{page,index} in visiblePages" :key="page.url">
            <button @click="pickedPage=index; switchPanel('Evidências')">{{ shortUrl(page.url) }}</button>
            <small>{{ page.parent ? 'Descoberta em '+shortUrl(page.parent) : 'Entrada' }} · Prof. {{ page.depth }}</small>
          </li>
        </ul>
        <div v-else-if="pages.length" class="studio-scroll">
          <table aria-label="Páginas da sessão"><thead><tr><th>Página</th><th>HTTP</th><th>Prof.</th><th>Título</th></tr></thead>
            <tbody><tr v-for="{page,index} in visiblePages" :key="page.url">
              <td><button class="quiet" @click="pickedPage=index; switchPanel('Evidências')">{{ shortUrl(page.url) }}</button></td>
              <td>{{ page.result?.metadata.status ?? '—' }}</td><td>{{ page.depth }}</td><td>{{ page.result?.metadata.title || page.error || '—' }}</td>
            </tr></tbody>
          </table>
        </div>
        <div v-if="pages.length > pageSize" class="studio-actions" aria-label="Paginação do Explorer">
          <button :disabled="pageNumber===0" @click="pageNumber--">Páginas anteriores</button>
          <span role="status">{{ pageNumber * pageSize + 1 }}–{{ Math.min((pageNumber + 1) * pageSize, pages.length) }} de {{ pages.length }}</span>
          <button :disabled="(pageNumber + 1) * pageSize >= pages.length" @click="pageNumber++">Próximas páginas</button>
        </div>
        <details v-if="audit?.result?.duplicate_groups?.length" class="subsection"><summary>Possível conteúdo duplicado</summary>
          <ul v-for="group in audit.result.duplicate_groups" :key="group[0]"><li v-for="address in group" :key="address">{{ address }}</li></ul>
        </details>
      </section>

      <section v-else-if="panel==='Evidências'" class="panel studio-section">
        <div class="section-head"><h2>Evidence Inspector</h2><button :aria-pressed="category==='Acessibilidade'" @click="category=category ? '' : 'Acessibilidade'">Accessibility Lab</button></div>
        <div class="studio-form-grid">
          <label>Página<select v-model="pickedPage"><option v-for="(page,index) in pageRows" :key="page.url" :value="index">{{ shortUrl(page.url) }}</option></select></label>
          <label>Buscar evidência<input v-model.trim="search" type="search"></label>
        </div>
        <p v-if="category" class="notice">Verificações estáticas. Contraste, foco e navegação exigem revisão em ambiente renderizado.</p>
        <p v-if="!inspected.length" class="empty">{{ pageRows[pickedPage]?.error || 'Nenhuma observação na seleção.' }}</p>
        <details v-if="pageRows[pickedPage]?.result" class="subsection"><summary>Metadados, indexação e redirecionamentos</summary>
          <pre>{{ JSON.stringify(pageRows[pickedPage]?.result?.metadata, null, 2) }}</pre>
        </details>
        <details v-for="{finding,index} in inspected" :key="index" class="finding">
          <summary><span><strong>{{ finding.title }}</strong><small>{{ finding.category }} · {{ finding.rule }}</small></span><span class="badge" :class="{issue:finding.state==='Problema observado'}">{{ finding.state }}</span></summary>
          <div class="evidence">
            <dl><dt>Origem e versão</dt><dd>{{ finding.source }} · regra v{{ finding.version }} · confiança {{ finding.confidence }}</dd>
              <dt>Análise</dt><dd>{{ analysisTime }} · {{ finding.url }}</dd>
              <dt>{{ finding.evidence_kind ?? 'Valor observado' }}</dt><dd><code>{{ finding.evidence }}</code></dd><template v-if="finding.excerpt"><dt>Estrutura do elemento · atributos sem valores</dt><dd><code>{{ finding.excerpt }}</code></dd></template><dt>Interpretação</dt><dd>{{ finding.client }}</dd>
              <dt>Recomendação</dt><dd>{{ finding.recommendation }}</dd><dt>Limitação</dt><dd>{{ finding.limitation }}</dd></dl>
            <button v-if="['Problema observado','Requer revisão'].includes(finding.state)" :disabled="pending" @click="addTask(index)">Adicionar ao plano</button>
          </div>
        </details>
      </section>

      <section v-else-if="panel==='Plano'" class="panel studio-section">
        <div class="section-head">
          <h2>Plano de melhorias</h2>
          <button v-if="tasks.length" :disabled="pending" @click="run(async () => downloadFile(await api<Blob>(path+'/plan'), 'sitelab-plan.md'))">Exportar plano</button>
        </div>
        <div v-if="tasks.length" class="studio-form-grid">
          <label>Buscar tarefa<input v-model.trim="search" type="search"></label>
          <label>Agrupar por<select v-model="taskGrouping"><option value="category">Categoria</option><option value="priority">Prioridade</option></select></label>
          <label>Filtrar prioridade<select v-model="taskPriority"><option value="">Todas</option><option v-for="item in priorities" :key="item">{{ item }}</option></select></label>
          <label>Filtrar estado<select v-model="taskStates"><option value="">Todos</option><option v-for="item in plans" :key="item">{{ item }}</option></select></label>
        </div>
        <p v-if="tasks.length && !taskGroups.length" class="empty">Nenhuma tarefa carregada corresponde aos filtros.</p>
        <p v-if="!tasks.length" class="empty">Adicione tarefas a partir das evidências.</p>
        <section v-for="[group, items] in taskGroups" :key="group"><h3>{{ group }}</h3>
        <details v-for="task in items" :key="task.id" class="finding">
          <summary><span><strong>{{ task.finding.title }}</strong><small>{{ task.finding.category }} · {{ shortUrl(task.page) }}</small></span><span class="badge">{{ task.verification?.verified ? 'Verificado em uma sessão' : task.status }}</span></summary>
          <form class="evidence studio-form" @submit.prevent="saveTask(task)">
            <p>{{ task.finding.recommendation }}</p>
            <div class="studio-form-grid">
              <label>Estado<select v-model="task.status"><option v-for="item in plans" :key="item">{{ item }}</option></select></label>
              <label>Prioridade<select v-model="task.priority"><option v-for="item in priorities" :key="item">{{ item }}</option></select></label>
              <label>Impacto esperado<input v-model="task.impact" maxlength="1000"></label>
              <label>Esforço<input v-model="task.effort" maxlength="200"></label>
            </div>
            <label>Notas<textarea v-model="task.notes" maxlength="3000"></textarea></label>
            <fieldset class="studio-checklist">
              <legend>Checklist de implementação</legend>
              <label v-for="[key,label] in checklistLabels" :key="key">
                <input type="checkbox" :checked="task.checklist?.[key] ?? false" @change="toggleChecklist(task,key,$event)"> {{ label }}
              </label>
            </fieldset>
            <div class="studio-actions"><button :disabled="pending">Salvar tarefa</button><button type="button" @click="action(task)">Baixar Markdown</button><button type="button" @click="action(task,true)">Copiar prompt para Codex</button>
              <button v-if="audit?.result && audit.id!==task.audit_id" type="button" @click="verify(task)">Verificar na sessão selecionada</button></div>
            <p v-if="task.verification?.audit_id === audit?.id && task.verification" role="status">{{ task.verification.verified ? 'Verificado nesta sessão.' : 'Correção inconclusiva nesta sessão.' }}</p>
          </form>
        </details>
        </section>
        <button v-if="moreTasks" :disabled="pending" @click="run(morePlan)">Carregar mais tarefas</button>
      </section>

      <section v-else class="panel studio-section">
        <div class="section-head"><h2>Evolução</h2><button v-if="change && audit" @click="emit('report', audit.id, prior)">Preparar relatório de evolução</button></div>
        <p v-if="!oldSessions.length" class="empty">Selecione uma sessão com uma auditoria anterior no mesmo escopo.</p>
        <form v-else class="studio-actions" @submit.prevent="compareSessions">
          <label>Sessão anterior<select v-model="prior" @change="change=undefined"><option v-for="item in oldSessions" :key="item.id" :value="item.id">{{ stamp(item.created) }}</option></select></label>
          <button :disabled="pending">Comparar sessões</button>
        </form>
        <button v-if="moreSessions" :disabled="pending" @click="run(moreHistory)">Carregar sessões anteriores</button>
        <div v-if="change" class="compare-grid">
          <details v-for="[key,label] in groups" :key="key" class="finding">
            <summary>{{ label }} <span class="count">{{ change[key].length }}</span></summary>
            <ul><li v-for="(item,index) in change[key]" :key="index">{{ item.title }} · {{ item.url }} <small v-if="item.comparison_reason">{{ item.comparison_reason }}</small></li></ul>
          </details>
        </div>
      </section>
    </template>
  </div>
</template>
