<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { Activity, ArrowDownToLine, ArrowRight, Box, ChevronRight, CircleHelp, ClipboardList, FlaskConical, Folder, GitCompareArrows, Globe2, History, ScanLine, Settings2, Upload, Users } from '@lucide/vue'
import { active, api, downloadFile, filterFindings, metricText } from './model'
import type { Audit, Comparison } from './model'

const Studio = defineAsyncComponent(() => import('./Studio.vue'))
const Clients = defineAsyncComponent(() => import('./Clients.vue'))
const navigation = [
  {name:'Projetos', icon:Folder},
  {name:'Inspeção', icon:ScanLine}, {name:'Histórico', icon:History},
  {name:'Comparação', icon:GitCompareArrows}, {name:'Relatórios', icon:ClipboardList}, {name:'Clientes', icon:Users}, {name:'Preferências', icon:Settings2},
]
const groups = [['new', 'Novos'], ['resolved', 'Resolvidos'], ['persistent', 'Persistentes'], ['changed', 'Alterados'], ['regressed', 'Regredidos'], ['missing', 'Inconclusivos']] as const
const metricNames = ['performance', 'accessibility', 'best-practices', 'seo', 'FCP', 'LCP', 'CLS', 'TBT', 'Speed Index']
const metricLabels: Record<string, string> = {performance:'Performance', accessibility:'Acessibilidade', 'best-practices':'Boas práticas', seo:'SEO'}
const view = ref('Inspeção')
const heading = ref<HTMLElement>()
const audits = ref<Audit[]>([])
const selected = ref<Audit>()
const runningId = ref('')
const url = ref('')
const authorized = ref(false)
const links = ref(false)
const error = ref('')
const message = ref('')
const waiting = ref(false)
const loading = ref(true)
const category = ref('')
const state = ref('')
const before = ref('')
const after = ref('')
const reportId = ref('')
const reportBefore = ref('')
const mode = ref('dev')
const format = ref('html')
const reportIdentity = ref('')
const reportNotes = ref('')
const reportSections = ref(['findings','coverage','metrics'])
const comparison = ref<Comparison>()
const theme = ref(localStorage.getItem('sitelab-theme') || 'auto')
const website = ref('')
const activeAudit = computed(() => audits.value.find(a => a.id === runningId.value))
const completed = computed(() => audits.value.filter(a => a.status.startsWith('Concluído')))
const findings = computed(() => selected.value?.result?.findings ?? [])
const categories = computed(() => [...new Set(findings.value.map(f => f.category))])
const visibleFindings = computed(() => filterFindings(findings.value, category.value, state.value))
const history = computed(() => audits.value.filter(a => !website.value || a.website === website.value))
const reportOptions = computed(() => completed.value.filter(a => {
  const target = completed.value.find(b => b.id === reportId.value)
  return target && a.url === target.url && a.demo === target.demo && a.project_id === target.project_id && a.id !== target.id
}))
let timer: ReturnType<typeof setTimeout> | undefined
let disposed = false

watch(theme, value => {
  document.documentElement.dataset.theme = value
  localStorage.setItem('sitelab-theme', value)
}, {immediate:true})
watch([before, after], () => comparison.value = undefined)
watch(reportId, () => reportBefore.value = '', {flush:'sync'})

function showError(cause: unknown) {
  error.value = cause instanceof Error ? cause.message : 'Ocorreu um erro.'
}

async function go(name: string) {
  view.value = name
  error.value = ''
  message.value = ''
  await nextTick()
  heading.value?.focus()
}

async function reportFor(id: string, previous: string) {
  try {
    await load()
    for (const candidate of [id, previous].filter(Boolean)) {
      if (!audits.value.some(item => item.id === candidate)) {
        const loaded = await api<Audit>('/audits/' + candidate)
        audits.value.push({...loaded, result:undefined})
      }
    }
    reportId.value = id
    reportBefore.value = previous
    mode.value = previous ? 'evolucao' : 'dev'
    await go('Relatórios')
  } catch (cause) { showError(cause) }
}

async function load() {
  audits.value = await api<Audit[]>('/audits')
  runningId.value = audits.value.find(a => active.includes(a.status))?.id ?? ''
  if (!reportId.value && completed.value[0]) reportId.value = completed.value[0].id
}

async function poll() {
  if (!runningId.value || disposed) return
  const id = runningId.value
  try {
    const item = await api<Audit>('/audits/' + id)
    if (disposed || id !== runningId.value) return
    audits.value = audits.value.map(a => a.id === id ? item : a)
    if (selected.value?.id === id) selected.value = item
    if (active.includes(item.status)) {
      timer = setTimeout(poll, 350)
    } else {
      runningId.value = ''
      await load()
    }
  } catch (cause) {
    showError(cause)
    timer = setTimeout(poll, 1500)
  }
}

onMounted(async () => {
  try {
    await load()
    if (runningId.value) {
      selected.value = activeAudit.value
      void poll()
    }
  } catch (cause) { showError(cause) }
  finally { loading.value = false }
})
onUnmounted(() => { disposed = true; clearTimeout(timer) })

async function start(demo = false, improved = false) {
  waiting.value = true
  error.value = ''
  try {
    const item = await api<Audit>('/audits', {
      method:'POST', body: JSON.stringify({url:url.value, authorized:authorized.value, verify_links:links.value, demo, improved}),
    })
    category.value = ''
    state.value = ''
    selected.value = item
    audits.value = [item, ...audits.value]
    runningId.value = item.id
    await go('Inspeção')
    void poll()
  } catch (cause) { showError(cause) }
  finally { waiting.value = false }
}

async function open(id: string) {
  try {
    selected.value = await api<Audit>('/audits/' + id)
    category.value = ''
    state.value = ''
    await go('Inspeção')
  } catch (cause) { showError(cause) }
}

async function cancel() {
  const id = runningId.value
  if (!id) return
  try {
    const item = await api<Audit>('/audits/' + id + '/cancel', {method:'POST'})
    if (selected.value?.id === id) selected.value = item
    clearTimeout(timer)
    await load()
  } catch (cause) { showError(cause) }
}

async function remove(id?: string) {
  if (!window.confirm(id ? 'Excluir esta auditoria?' : 'Excluir todo o histórico?')) return
  try {
    await api('/audits' + (id ? '/' + id : ''), {method:'DELETE'})
    if (!id || selected.value?.id === id) selected.value = undefined
    if (!id || reportId.value === id) reportId.value = ''
    comparison.value = undefined
    await load()
  } catch (cause) { showError(cause) }
}

async function importFile(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file || !selected.value) return
  const id = selected.value.id
  error.value = ''
  message.value = ''
  try {
    if (file.size > 5_000_000) throw new Error('O arquivo deve ter até 5 MB.')
    const updated = await api<Audit>('/audits/' + id + '/lighthouse', {method:'PUT', body:await file.text()})
    if (selected.value?.id === id) selected.value = updated
    message.value = 'Relatório Lighthouse importado.'
  } catch (cause) { showError(cause) }
  finally { input.value = '' }
}

async function compare() {
  error.value = ''
  try {
    comparison.value = await api<Comparison>('/comparison?' + new URLSearchParams({before:before.value, after:after.value}))
  } catch (cause) { showError(cause) }
}

interface ReportDraft {
  identity: string
  notes: string
  sections: string[]
  format: string
  before: string | null
}

interface ReportVersion {
  id: string
  mode: string
  format: string
  identity: string
  created: string
}

const versions = ref<ReportVersion[]>([])
const versionHistoryAudit = ref('')
const moreVersions = ref(false)
const busyVersion = ref(false)
watch(reportId, () => { versions.value = []; versionHistoryAudit.value = ''; moreVersions.value = false })

function draftValues(): ReportDraft {
  return {
    identity:reportIdentity.value, notes:reportNotes.value, sections:reportSections.value,
    format:format.value, before:reportBefore.value || null,
  }
}

async function loadVersions(id: string, append = false) {
  const offset = append ? versions.value.length : 0
  const entries = await api<ReportVersion[]>('/audits/' + id + '/report-versions?offset=' + offset)
  if (id !== reportId.value) return
  versions.value = append ? [...versions.value, ...entries] : entries
  moreVersions.value = entries.length === 25
  versionHistoryAudit.value = id
}

async function versionAction(action: 'save' | 'list' | 'more' | 'download' | 'delete', entry?: ReportVersion) {
  const id = reportId.value
  if (!id || busyVersion.value) return
  if (action === 'delete' && !window.confirm('Excluir esta versão do relatório?')) return
  busyVersion.value = true
  error.value = ''
  message.value = ''
  const base = '/audits/' + id + '/report-versions'
  try {
    if (action === 'save') {
      await api(base + '?' + new URLSearchParams({mode:mode.value}), {method:'POST', body:JSON.stringify(draftValues())})
      message.value = 'Versão do relatório arquivada.'
    } else if (action === 'download' && entry) {
      downloadFile(await api<Blob>(base + '/' + entry.id), 'sitelab-' + entry.mode + '-' + entry.id + '.' + entry.format)
      return
    } else if (action === 'delete' && entry) {
      await api(base + '/' + entry.id, {method:'DELETE'})
    }
    await loadVersions(id, action === 'more')
  } catch (cause) { showError(cause) }
  finally { busyVersion.value = false }
}

async function reportDraft(save: boolean) {
  error.value = ''
  message.value = ''
  try {
    const address = '/audits/' + reportId.value + '/report-draft?' + new URLSearchParams({mode:mode.value})
    if (save) {
      const draft = draftValues()
      await api(address, {method:'PUT', body:JSON.stringify(draft)})
      message.value = 'Rascunho salvo nesta auditoria.'
      return
    }
    const draft = await api<ReportDraft | null>(address)
    if (!draft) {
      message.value = 'Nenhum rascunho salvo para este relatório.'
      return
    }
    reportIdentity.value = draft.identity
    reportNotes.value = draft.notes
    reportSections.value = draft.sections
    format.value = draft.format
    const before = draft.before
    reportBefore.value = reportOptions.value.some(item => item.id === before) ? before ?? '' : ''
    message.value = before && !reportBefore.value ? 'Rascunho carregado. Escolha uma sessão anterior disponível.' : 'Rascunho carregado.'
  } catch (cause) { showError(cause) }
}

async function download() {
  error.value = ''
  try {
    const params = new URLSearchParams({
      mode:mode.value, format:format.value, identity:reportIdentity.value,
      notes:reportNotes.value, sections:reportSections.value.join(','),
    })
    if (reportBefore.value) params.set('before', reportBefore.value)
    const blob = await api<Blob>('/audits/' + reportId.value + '/report?' + params)
    const href = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = href
    link.download = 'sitelab-' + mode.value + '.' + format.value
    link.click()
    setTimeout(() => URL.revokeObjectURL(href), 1000)
  } catch (cause) { showError(cause) }
}

function stamp(value: string) {
  return new Intl.DateTimeFormat('pt-BR', {dateStyle:'short', timeStyle:'medium'}).format(new Date(value))
}

function badge(status: string) {
  return {'good': status === 'Aprovado' || status === 'Concluído', 'warn': status === 'Requer revisão' || status === 'Concluído parcialmente', 'issue': status === 'Problema observado' || status === 'Falhou'}
}
</script>

<template>
  <a class="skip" href="#conteudo">Ir para o conteúdo</a>
  <div class="workspace">
    <aside class="sidebar">
      <button class="brand" @click="go('Inspeção')"><span class="brand-icon"><ScanLine :size="23"/></span><span>SiteLab<small>WEB INTELLIGENCE STUDIO</small></span></button>
      <nav aria-label="Navegação principal">
        <button v-for="item in navigation" :key="item.name" :class="{chosen:view===item.name}" :aria-current="view===item.name ? 'page' : undefined" @click="go(item.name)">
          <component :is="item.icon" :size="17" aria-hidden="true"/>{{ item.name }}
        </button>
      </nav>
      <div class="sidebar-foot"><span class="local-dot"></span> Sessão local <small>v0.3.0-dev.0</small></div>
    </aside>
    <main id="conteudo" class="content" tabindex="-1">
      <header class="topbar"><span><FlaskConical :size="16"/> Bancada <ChevronRight :size="13"/> {{ view }}</span><span class="local"><span class="local-dot"></span> Dados no dispositivo</span></header>
      <div class="page">
        <p v-if="error" role="alert" class="notice issue">{{ error }}</p>
        <p v-if="message" role="status" class="notice good">{{ message }}</p>
        <p v-if="loading" role="status" class="notice">Carregando o histórico…</p>
        <Studio v-if="view === 'Projetos'" @inspection="open" @report="reportFor"/>
        <Clients v-else-if="view === 'Clientes'" @inspection="open"/>
        <template v-else-if="view === 'Inspeção'">
          <section class="hero" aria-labelledby="inspection-heading">
            <div class="reticle" aria-hidden="true"><span></span><span></span><span></span><ScanLine :size="68" :stroke-width="0.8"/></div>
            <div class="hero-text"><p class="eyebrow"><Activity :size="15"/> Auditoria técnica de websites</p>
            <h1 id="inspection-heading" ref="heading" tabindex="-1">Nova inspeção</h1>
            <p>Examine o HTML, os cabeçalhos e as referências de uma página. Acompanhe as evidências e compare suas auditorias ao longo do tempo.</p></div>
            <form class="inspect-form" @submit.prevent="start()">
              <label for="target">URL da página</label>
              <div class="url-row"><div class="url-field"><Globe2 :size="19" aria-hidden="true"/><input id="target" v-model.trim="url" type="url" required placeholder="https://seu-site.com.br"></div>
                <button class="primary" :disabled="!!runningId || waiting">Iniciar inspeção <ArrowRight :size="17"/></button></div>
              <div class="options"><label><input v-model="authorized" type="checkbox" required> Tenho autorização para inspecionar este endereço</label>
              <label><input v-model="links" type="checkbox"> Verificar referências na mesma origem</label></div>
            </form>
          </section>
          <section v-if="activeAudit" class="panel status-panel" aria-labelledby="progress-heading">
            <div class="section-head"><h2 id="progress-heading">Inspeção em andamento</h2><button @click="cancel">Cancelar auditoria</button></div>
            <p role="status">{{ activeAudit.status }}</p>
            <ol class="steps"><li v-for="stage in active" :key="stage" :class="{done:active.indexOf(stage)<active.indexOf(activeAudit.status)}" :aria-current="stage===activeAudit.status ? 'step' : undefined">{{ stage }}</li></ol>
          </section>
          <section v-if="selected && !active.includes(selected.status)" class="panel result" aria-labelledby="result-heading">
            <div class="section-head"><div><p class="eyebrow">{{ selected.demo ? 'Demonstração · dados fictícios' : 'Resultado da inspeção' }}</p>
            <h2 id="result-heading">{{ selected.url }}</h2><small>{{ stamp(selected.created) }}</small></div>
            <span class="badge" :class="badge(selected.status)">{{ selected.status }}</span></div>
            <p v-if="selected.error" class="notice issue">{{ selected.error }}</p>
            <template v-if="selected.result">
              <dl class="metrics"><div><dt>Resposta HTTP</dt><dd>{{ selected.result.metadata.status ?? '—' }}</dd></div>
                <div><dt>Transferência do documento</dt><dd>{{ selected.result.metadata.wire_bytes == null ? '—' : selected.result.metadata.wire_bytes.toLocaleString('pt-BR') + ' B' }}</dd></div>
                <div><dt>Documento descomprimido</dt><dd>{{ selected.result.metadata.body_bytes == null ? '—' : selected.result.metadata.body_bytes.toLocaleString('pt-BR') + ' B' }}</dd></div>
                <div><dt>Tempo de coleta HTTP</dt><dd>{{ selected.result.metadata.elapsed_ms === null ? '—' : metricText({value:selected.result.metadata.elapsed_ms,unit:'ms'}) }}</dd></div></dl>
              <details class="subsection"><summary>Dados da coleta</summary><p>Destino final · {{ selected.result.metadata.final_url }}</p>
              <p>Tipo de conteúdo · {{ selected.result.metadata.content_type || 'Ausente' }}</p>
              <ul v-if="selected.result.metadata.redirects.length"><li v-for="[code, address] in selected.result.metadata.redirects" :key="address">{{ code }} · {{ address }}</li></ul>
              <p v-else>Sem redirecionamentos HTTP registrados.</p></details>
              <div class="section-head findings-head"><h3>Descobertas <span class="count">{{ findings.length }}</span></h3><button @click="reportId=selected.id; go('Relatórios')"><ArrowDownToLine :size="16"/> Exportar</button></div>
              <div class="filters"><label>Categoria<select v-model="category"><option value="">Todas</option><option v-for="item in categories" :key="item">{{ item }}</option></select></label>
                <label>Estado<select v-model="state"><option value="">Todos</option><option v-for="item in ['Aprovado','Problema observado','Requer revisão','Não verificado','Não aplicável']" :key="item">{{ item }}</option></select></label></div>
              <p v-if="!visibleFindings.length" class="empty">Nenhuma descoberta corresponde aos filtros.</p>
              <details v-for="finding in visibleFindings" :key="finding.rule+finding.category+finding.resource" class="finding">
                <summary><span><strong>{{ finding.title }}</strong><small>{{ finding.category }} · {{ finding.rule }}</small></span><span class="badge" :class="badge(finding.state)">{{ finding.state }}</span></summary>
                <div class="evidence"><p>{{ finding.client }}</p><dl>
                  <template v-if="finding.source"><dt>Origem da evidência</dt><dd>{{ finding.source }} · regra v{{ finding.version ?? 1 }}<template v-if="finding.confidence"> · confiança {{ finding.confidence }}</template></dd></template>
                  <template v-if="finding.url"><dt>URL observada</dt><dd>{{ finding.url }}</dd></template>
                  <dt>{{ finding.evidence_kind ?? 'Evidência' }} · {{ finding.resource }}</dt><dd><code>{{ finding.evidence }}</code></dd>
                  <template v-if="finding.excerpt"><dt>Estrutura do elemento</dt><dd><code>{{ finding.excerpt }}</code></dd></template>
                  <dt>Recomendação</dt><dd>{{ finding.recommendation }}</dd><dt>Limitação</dt><dd>{{ finding.limitation }}</dd></dl></div>
              </details>
              <details class="subsection"><summary>Recursos e links · {{ selected.result.resources.length }}</summary>
                <ul class="resources"><li v-for="item in selected.result.resources" :key="item.kind+item.url">{{ item.kind }} · {{ item.same_origin ? 'Mesma origem' : 'Outra origem' }} · {{ item.url }} <span class="badge" :class="badge(item.state)">{{ item.state }} {{ item.http_status }}</span></li></ul>
              </details>
              <section class="lighthouse"><div class="section-head"><h3>Lighthouse · Laboratório</h3><label class="upload"><Upload :size="16"/> Importar JSON <input type="file" accept=".json,application/json" @change="importFile"></label></div>
                <template v-if="selected.result.lighthouse"><p>Versão {{ selected.result.lighthouse.version }}</p>
                <dl class="metrics lab"><div v-for="metric in metricNames" :key="metric"><dt>{{ metricLabels[metric] ?? metric }}</dt><dd>{{ metricText(selected.result.lighthouse.metrics[metric]) }}</dd></div></dl>
                <details class="subsection"><summary>Condições de execução</summary><pre>{{ JSON.stringify({ ...selected.result.lighthouse.conditions, ...selected.result.lighthouse.environment }, null, 2) }}</pre></details>
                <details class="subsection"><summary>Oportunidades · {{ selected.result.lighthouse.opportunities.length }}</summary><ul><li v-for="opportunity in selected.result.lighthouse.opportunities" :key="opportunity.id">{{ opportunity.title }} · {{ opportunity.evidence }} <template v-if="opportunity.estimated_ms !== null">· Economia estimada {{ opportunity.estimated_ms }} ms</template></li></ul></details></template>
                <p v-else>Importe o JSON salvo no painel Lighthouse do Chrome DevTools para consultar métricas do navegador.</p>
              </section>
            </template>
          </section>
          <div class="overview">
            <section class="panel recent"><div class="section-head"><h2><History :size="18"/> Inspeções recentes</h2><button class="quiet" @click="go('Histórico')">Ver histórico <ArrowRight :size="15"/></button></div>
              <p v-if="!audits.length" class="empty">Sua primeira inspeção aparecerá aqui.</p>
              <button v-for="item in audits.slice(0, 4)" :key="item.id" class="history-row" @click="open(item.id)"><Globe2 :size="18"/><span><strong>{{ item.url }}</strong><small>{{ stamp(item.created) }}{{ item.demo ? ' · Demonstração' : '' }}</small></span><span class="badge" :class="badge(item.status)">{{ item.status }}</span><ChevronRight :size="17"/></button>
            </section>
            <section class="panel demo"><div class="demo-icon"><Box :size="23"/></div><h2>Bancada de demonstração</h2><p>Explore as descobertas de um ateliê fictício com HTML de exemplo e sem acesso à rede.</p>
              <button :disabled="!!runningId || waiting" @click="start(true)">Abrir demonstração <ArrowRight :size="16"/></button>
              <button v-if="audits.some(a=>a.demo && a.status.startsWith('Concluído'))" :disabled="!!runningId || waiting" @click="start(true,true)">Inspecionar versão revisada</button></section>
          </div>
        </template>
        <template v-else-if="view === 'Histórico'">
          <h1 ref="heading" tabindex="-1">Histórico de websites</h1>
          <section class="panel">
            <div class="section-head"><label>Website<select v-model="website"><option value="">Todos os websites</option><option v-for="item in [...new Set(audits.map(a=>a.website))]" :key="item">{{ item }}</option></select></label><button :disabled="!audits.length || !!runningId" @click="remove()">Limpar histórico</button></div>
            <p v-if="!history.length" class="empty">Nenhuma inspeção no histórico.</p>
            <div v-for="item in history" :key="item.id" class="history-line"><button class="history-row" @click="open(item.id)"><Globe2 :size="18"/><span><strong>{{ item.url }}</strong><small>{{ stamp(item.created) }}{{ item.demo ? ' · Demonstração' : '' }}</small></span><span class="badge" :class="badge(item.status)">{{ item.status }}</span></button><button class="quiet" :disabled="active.includes(item.status)" :aria-label="'Excluir auditoria de '+item.url" @click="remove(item.id)">Excluir</button></div>
          </section>
        </template>
        <template v-else-if="view === 'Comparação'">
          <h1 ref="heading" tabindex="-1">Comparar inspeções</h1>
          <form class="panel form-panel" @submit.prevent="compare">
            <label>Antes<select v-model="before" required><option disabled value="">Selecione uma inspeção</option><option v-for="item in completed" :key="item.id" :value="item.id">{{ item.url }} · {{ stamp(item.created) }}</option></select></label>
            <label>Depois<select v-model="after" required><option disabled value="">Selecione uma inspeção</option><option v-for="item in completed.filter(a=>a.id!==before)" :key="item.id" :value="item.id">{{ item.url }} · {{ stamp(item.created) }}</option></select></label>
            <button class="primary" :disabled="completed.length<2 || before===after">Comparar</button>
            <p v-if="completed.length<2" class="empty">Conclua duas inspeções da mesma página.</p>
          </form>
          <section v-if="comparison" class="panel">
            <div class="compare-grid"><section v-for="[key,label] in groups" :key="key"><h2>{{ label }} <span class="count">{{ comparison[key].length }}</span></h2><ul v-if="comparison[key].length"><li v-for="item in comparison[key]" :key="item.rule+item.category+item.resource+item.url">{{ item.title }} · {{ item.resource }}</li></ul><p v-else>Nenhuma alteração neste grupo.</p></section></div>
            <h2>Métricas de laboratório</h2><p v-if="!comparison.compatible">Comparabilidade das métricas não estabelecida pelas condições disponíveis.</p>
            <dl v-if="comparison.metrics.length" class="metrics lab"><div v-for="item in comparison.metrics" :key="item.name"><dt>{{ metricLabels[item.name] ?? item.name }}</dt><dd>{{ metricText(item.before) }} → {{ metricText(item.after) }}</dd><small>Variação {{ item.delta === null ? '—' : item.delta.toLocaleString('pt-BR') }}</small></div></dl>
            <details v-if="comparison.configuration.length" class="subsection"><summary>Diferenças de configuração</summary><pre>{{ JSON.stringify(comparison.configuration, null, 2) }}</pre></details>
          </section>
        </template>
        <template v-else-if="view === 'Relatórios'">
          <h1 ref="heading" tabindex="-1">Relatórios</h1>
          <form class="panel form-panel" @submit.prevent="download">
            <label>Inspeção<select v-model="reportId" required><option disabled value="">Selecione uma inspeção</option><option v-for="item in completed" :key="item.id" :value="item.id">{{ item.url }} · {{ stamp(item.created) }}</option></select></label>
            <label>Comparar com<select v-model="reportBefore"><option value="">Sem comparação</option><option v-for="item in reportOptions" :key="item.id" :value="item.id">{{ stamp(item.created) }}</option></select></label>
            <label>Público<select v-model="mode"><option value="dev">Desenvolvedor</option><option value="cliente">Executivo</option><option value="evolucao">Evolução</option></select></label>
            <label>Formato<select v-model="format"><option value="html">HTML para leitura e impressão</option><option value="md">Markdown</option><option value="json">JSON versionado</option></select></label>
            <details class="subsection"><summary>Identidade, notas e seções</summary>
              <div class="studio-form"><label>Identidade<input v-model.trim="reportIdentity" maxlength="120"></label>
                <label>Observações do relatório<textarea v-model.trim="reportNotes" maxlength="1000"></textarea></label>
                <label><input v-model="reportSections" type="checkbox" value="findings"> Observações e evidências</label>
                <label><input v-model="reportSections" type="checkbox" value="coverage"> Cobertura e coleta</label>
                <label><input v-model="reportSections" type="checkbox" value="metrics"> Métricas de laboratório</label>
              </div>
            </details>
            <p v-if="format==='html'"><CircleHelp :size="16"/> Abra o arquivo exportado e use a opção de impressão do navegador para salvar em PDF.</p>
            <div class="studio-actions">
              <button type="button" :disabled="!reportId" @click="reportDraft(true)">Salvar rascunho</button>
              <button type="button" :disabled="!reportId" @click="reportDraft(false)">Carregar rascunho</button>
            </div>
            <div class="studio-actions">
              <button type="button" :disabled="!reportId || busyVersion" @click="versionAction('save')">Arquivar versão</button>
              <button type="button" :disabled="!reportId || busyVersion" @click="versionAction('list')">Ver versões arquivadas</button>
            </div>
            <section v-if="versionHistoryAudit" class="subsection" aria-labelledby="report-versions-title">
              <h2 id="report-versions-title">Versões arquivadas</h2>
              <p v-if="!versions.length" class="empty">Nenhuma versão desta auditoria foi arquivada.</p>
              <ul class="report-version-list">
                <li v-for="entry in versions" :key="entry.id">
                  <p>{{ entry.identity || 'SiteLab' }} · {{ {dev:'Técnico', cliente:'Executivo', evolucao:'Evolução'}[entry.mode] }} · {{ entry.format.toUpperCase() }} · {{ stamp(entry.created) }}</p>
                  <div class="studio-actions">
                    <button type="button" :disabled="busyVersion" @click="versionAction('download',entry)">Baixar versão</button>
                    <button type="button" :disabled="busyVersion" @click="versionAction('delete',entry)">Excluir versão</button>
                  </div>
                </li>
              </ul>
              <button v-if="moreVersions" type="button" :disabled="busyVersion" @click="versionAction('more')">Carregar mais versões</button>
            </section>
            <button class="primary" :disabled="!completed.length"><ArrowDownToLine :size="17"/> Baixar relatório</button>
          </form>
        </template>
        <template v-else>
          <h1 ref="heading" tabindex="-1">Preferências</h1>
          <section class="panel form-panel"><label>Tema<select v-model="theme"><option value="auto">Automático</option><option value="light">Claro</option><option value="dark">Escuro</option></select></label>
          <h2>Browser Lab</h2><p>A coleta externa renderizada está indisponível. Importe Lighthouse de uma execução autorizada pelo responsável pelo website.</p>
          <p>O histórico avulso mantém até 60 inspeções. As sessões de projetos têm orçamento próprio.</p></section>
        </template>
      </div>
      <footer>SiteLab <span>Web Intelligence Studio</span></footer>
    </main>
  </div>
</template>
