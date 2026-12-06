import {expect, test} from '@playwright/test'
import {mkdir, readFile} from 'node:fs/promises'
import {resolve} from 'node:path'

test('inspeciona, importa, compara, exporta, cancela e mantém histórico', async ({page}) => {
  await page.goto('/')
  await page.keyboard.press('Tab')
  await expect(page.getByRole('link', {name:'Ir para o conteúdo'})).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.locator('#conteudo')).toBeFocused()
  await page.getByLabel('URL da página').fill('https://fixture.example/')
  await page.getByLabel('Tenho autorização').check()
  await page.getByRole('button', {name:'Iniciar inspeção'}).click()
  await expect(page.getByRole('heading', {name:'https://fixture.example/'})).toBeVisible()
  await page.getByLabel('Categoria').selectOption('Acessibilidade')
  await page.getByRole('combobox', {name:'Estado', exact:true}).selectOption('Problema observado')
  await page.getByText('Texto alternativo', {exact:true}).click()
  await expect(page.getByText('1 elemento(s) sinalizado(s)')).toBeVisible()
  await page.getByRole('button', {name:'Abrir demonstração'}).click()
  await expect(page.getByRole('heading', {name:'https://atelier.example/'})).toBeVisible()
  await page.locator('input[type=file]').setInputFiles({
    name:'lighthouse.json', mimeType:'application/json',
    buffer:Buffer.from(JSON.stringify({
      requestedUrl:'https://atelier.example/', finalDisplayedUrl:'https://atelier.example/',
      lighthouseVersion:'13.0.0', configSettings:{formFactor:'mobile'},
      environment:{networkUserAgent:'Chromium de teste'},
      categories:{performance:{score:.92}},
      audits:{'largest-contentful-paint':{numericValue:1243}},
    })),
  })
  await expect(page.getByRole('status').filter({hasText:'Relatório Lighthouse importado'})).toBeVisible()
  await expect(page.getByText('92 pontos', {exact:true})).toBeVisible()
  const revised = page.waitForResponse(response => response.url().endsWith('/api/audits') && response.request().method()==='POST')
  await page.getByRole('button', {name:'Inspecionar versão revisada'}).click()
  expect((await revised).status()).toBe(202)
  await expect(page.locator('details.finding').filter({hasText:'Texto alternativo'})).toContainText('Aprovado')
  await page.getByRole('button', {name:'Comparação', exact:true}).click()
  const before = page.getByRole('combobox', {name:'Antes', exact:true})
  const after = page.getByRole('combobox', {name:'Depois', exact:true})
  await before.selectOption({index:2})
  await after.selectOption({index:1})
  await page.getByRole('button', {name:'Comparar', exact:true}).click()
  await expect(page.getByRole('heading', {name:'Resolvidos 2'})).toBeVisible()
  await page.getByRole('button', {name:'Relatórios', exact:true}).click()
  const download = page.waitForEvent('download')
  await page.getByRole('button', {name:'Baixar relatório'}).click()
  expect((await download).suggestedFilename()).toBe('sitelab-dev.html')
  await page.reload()
  await page.getByRole('button', {name:'Histórico', exact:true}).click()
  await expect(page.getByRole('heading', {name:'Histórico de websites'})).toBeVisible()
  await expect(page.getByRole('button', {name:/atelier.example/})).toHaveCount(4)
  await page.getByRole('button', {name:'Inspeção', exact:true}).click()
  await page.getByLabel('URL da página').fill('https://cancel.example/')
  await page.getByLabel('Tenho autorização').check()
  await page.getByRole('button', {name:'Iniciar inspeção'}).click()
  await expect(page.locator('[aria-current="step"]')).toHaveText('Coletando dados')
  await page.getByRole('button', {name:'Cancelar auditoria'}).click()
  await expect(page.locator('.result .badge')).toHaveText('Cancelado')
  await page.getByRole('button', {name:'Preferências', exact:true}).click()
  await page.getByLabel('Tema').selectOption('dark')
  await expect(page.locator('html')).toHaveAttribute('data-theme','dark')
  await page.reload()
  await expect(page.locator('html')).toHaveAttribute('data-theme','dark')
})

test('captura a demonstração em quatro tamanhos', async ({page}) => {
  test.skip(!process.env.E2E_SCREENSHOTS, 'Capturas opcionais')
  await page.goto('/')
  await page.getByRole('button', {name:'Abrir demonstração'}).click()
  await expect(page.getByRole('heading', {name:'https://atelier.example/'})).toBeVisible()
  await expect(page.getByText('Texto alternativo', {exact:true})).toBeVisible()
  const folder = resolve('../docs/screenshots')
  await mkdir(folder,{recursive:true})
  for (const [width,height] of [[1920,1080],[1440,900],[768,1024],[375,812]]) {
    await page.setViewportSize({width,height})
    await page.evaluate(() => window.scrollTo(0,0))
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width)
    await page.screenshot({path:resolve(folder,`sitelab-${width}x${height}.png`), animations:'disabled'})
  }
})

test('acompanha um projeto da coleta à verificação', async ({page}) => {
  await page.goto('/')
  await page.getByRole('button', {name:'Projetos', exact:true}).click()
  await page.getByRole('button', {name:'Novo projeto'}).click()
  await page.getByLabel('Nome do projeto').fill('Ateliê Horizonte')
  await page.getByLabel('Endereço autorizado').fill('https://studio.example/')
  await page.getByRole('button', {name:'Salvar projeto'}).click()
  const heading = page.getByRole('heading', {name:'Ateliê Horizonte'})
  await expect(heading).toBeVisible()
  async function crawl(checkNavigation = false) {
    await page.getByLabel('Tenho autorização para auditar este escopo').check()
    await page.getByRole('button', {name:'Iniciar auditoria do projeto'}).click()
    if (checkNavigation) {
      await expect(page.getByRole('status').filter({hasText:'Coletando dados'})).toBeVisible()
      await page.getByRole('button', {name:'Website Explorer'}).click()
      await expect(page.getByRole('heading', {name:'Website Explorer'})).toBeVisible()
      await page.getByRole('button', {name:'Sessões', exact:true}).click()
    }
    await expect(page.getByRole('status').filter({hasText:'Concluído'})).toBeVisible({timeout:15000})
  }
  await crawl(true)
  await page.getByRole('button', {name:'Website Explorer'}).click()
  await expect(page.getByRole('table').getByRole('row')).toHaveCount(4)
  await page.getByLabel('Resposta HTTP').selectOption('4')
  await expect(page.getByRole('table').getByRole('row')).toHaveCount(2)
  await expect(page.getByRole('button', {name:'/arquivo', exact:true})).toBeVisible()
  await page.getByLabel('Resposta HTTP').selectOption('')
  if (process.env.E2E_SCREENSHOTS) {
    const folder = resolve('../docs/screenshots')
    await mkdir(folder,{recursive:true})
    for (const [width,height] of [[1920,1080],[1440,900],[1280,720],[768,1024],[375,812]]) {
      await page.setViewportSize({width,height})
      await page.evaluate(() => window.scrollTo(0,0))
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width)
      await page.screenshot({path:resolve(folder,`studio-${width}x${height}.png`), animations:'disabled'})
    }
  }
  await page.getByRole('button', {name:'/portfolio', exact:true}).click()
  await page.getByText('Revisar img', {exact:true}).click()
  await page.getByRole('button', {name:'Adicionar ao plano'}).click()
  await expect(page.getByRole('status').filter({hasText:'Tarefa adicionada'})).toBeVisible()
  await page.getByRole('button', {name:'Plano', exact:true}).click()
  await page.getByText('Revisar img', {exact:true}).click()
  await page.getByLabel('Localizei a origem no código').check()
  await page.getByRole('button', {name:'Salvar tarefa'}).click()
  await expect(page.getByRole('status').filter({hasText:'Tarefa salva'})).toBeVisible()
  const wholePlan = page.waitForEvent('download')
  await page.getByRole('button', {name:'Exportar plano', exact:true}).click()
  expect(await readFile(await (await wholePlan).path(), 'utf8')).toContain('[x] Localize')
  const plan = page.waitForEvent('download')
  await page.getByRole('button', {name:'Baixar Markdown'}).click()
  expect((await plan).suggestedFilename()).toBe('sitelab-task.md')
  await page.getByRole('button', {name:'Sessões', exact:true}).click()
  await crawl()
  await page.getByRole('button', {name:'Plano', exact:true}).click()
  await page.getByText('Revisar img', {exact:true}).click()
  await page.getByRole('button', {name:'Verificar na sessão selecionada'}).click()
  await expect(page.getByText('Verificado nesta sessão.')).toBeVisible()
  await page.getByRole('button', {name:'Evolução', exact:true}).click()
  await page.getByRole('button', {name:'Comparar sessões'}).click()
  const resolved = page.locator('details').filter({has:page.locator('summary').getByText('Resolvidos 2', {exact:true})})
  await resolved.locator('summary').click()
  await expect(resolved.getByRole('listitem')).toHaveCount(2)
  await expect(resolved.getByText('Revisar img · https://studio.example/portfolio', {exact:true})).toBeVisible()
  const added = page.locator('details').filter({has:page.locator('summary').getByText('Novos 1', {exact:true})})
  await added.locator('summary').click()
  await expect(added.getByText('Idioma declarado · https://studio.example/', {exact:true})).toBeVisible()
  await page.getByRole('button', {name:'Preparar relatório de evolução'}).click()
  await page.getByText('Identidade, notas e seções', {exact:true}).click()
  await page.getByLabel('Identidade', {exact:true}).fill('Ateliê & Café')
  await page.getByRole('button', {name:'Salvar rascunho'}).click()
  await expect(page.getByRole('status').filter({hasText:'Rascunho salvo'})).toBeVisible()
  await page.getByLabel('Identidade', {exact:true}).clear()
  await page.getByRole('button', {name:'Carregar rascunho'}).click()
  await expect(page.getByLabel('Identidade', {exact:true})).toHaveValue('Ateliê & Café')
  await page.getByRole('button', {name:'Arquivar versão'}).click()
  await expect(page.getByRole('heading', {name:'Versões arquivadas'})).toBeVisible()
  const archive = page.waitForEvent('download')
  await page.getByRole('button', {name:'Baixar versão', exact:true}).click()
  expect(await readFile(await (await archive).path(), 'utf8')).toContain('Ateliê &amp; Café')
  const report = page.waitForEvent('download')
  await page.getByRole('button', {name:'Baixar relatório'}).click()
  const exported = await report
  expect(exported.suggestedFilename()).toBe('sitelab-evolucao.html')
  const content = await readFile(await exported.path(), 'utf8')
  expect(content).toContain('Ateliê &amp; Café')
  const paper = await page.context().newPage()
  await paper.emulateMedia({media:'print'})
  await paper.setContent(content)
  await expect(paper.getByRole('heading', {name:'Relatório de evolução · SiteLab'})).toBeVisible()
  expect((await paper.pdf()).subarray(0, 4).toString()).toBe('%PDF')
  await paper.close()
})


test('navega no cadastro de clientes com teclado e preserva arquivamento', async ({page}) => {
  await page.emulateMedia({reducedMotion:'reduce', colorScheme:'dark'})
  await page.setViewportSize({width:375,height:812})
  await page.goto('/')
  const clients = page.getByRole('button', {name:'Clientes', exact:true})
  await clients.focus()
  await page.keyboard.press('Enter')
  await page.getByRole('button', {name:'Novo cliente'}).click()
  await page.getByLabel('Nome do negócio').fill('Oficina & Arte')
  await page.getByLabel('Próxima ação').fill('Conferir a página inicial')
  await page.getByRole('button', {name:'Salvar cliente'}).click()
  const detail = page.getByRole('heading', {name:'Oficina & Arte'})
  await expect(detail).toBeFocused()
  await expect(page.getByText('Conferir a página inicial')).toBeVisible()
  await page.getByRole('button', {name:'Editar cliente'}).click()
  await page.getByLabel('Arquivar cliente').check()
  await page.getByRole('button', {name:'Salvar cliente'}).click()
  await page.getByRole('button', {name:'Todos os clientes'}).click()
  const client = page.getByRole('button', {name:/Oficina & Arte/})
  await expect(client).toHaveCount(0)
  await page.getByLabel('Incluir arquivados').check()
  await expect(client).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(375)
})


test('mantém contraste do texto primário e reflow com ampliação', async ({page}) => {
  await page.setViewportSize({width:768,height:1024})
  await page.goto('/')
  for (const colorScheme of ['light','dark'] as const) {
    await page.emulateMedia({colorScheme, reducedMotion:'reduce'})
    const contrast = await page.evaluate(() => {
      const style = getComputedStyle(document.documentElement)
      const luminance = (color: string) => {
        const rgb = color.match(/[0-9.]+/g)?.slice(0,3).map(Number) ?? []
        const channels = color.startsWith('color(srgb') ? rgb : rgb.map(value => value / 255)
        return channels.reduce((total, value, index) => total + [0.2126,0.7152,0.0722][index]
          * (value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4), 0)
      }
      const levels = [luminance(style.color), luminance(style.backgroundColor)].sort((a,b)=>b-a)
      return (levels[0] + 0.05) / (levels[1] + 0.05)
    })
    expect(contrast).toBeGreaterThanOrEqual(4.5)
  }
  await page.getByRole('button', {name:'Projetos', exact:true}).click()
  await expect(page.getByRole('heading', {name:'Websites acompanhados'})).toBeVisible()
  await page.evaluate(() => { document.querySelector<HTMLElement>('#app')?.style.setProperty('zoom','2') })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(768)
})

test('mantém foco, contraste de controles e erro legível pelo teclado', async ({page}) => {
  await page.setViewportSize({width:375,height:812})
  await page.goto('/')
  const projectNavigation = page.getByRole('button', {name:'Projetos', exact:true})
  await projectNavigation.focus()
  await expect(projectNavigation).toHaveCSS('outline-width', '3px')
  await page.keyboard.press('Enter')
  await page.getByRole('button', {name:'Novo projeto'}).click()
  const address = page.getByRole('textbox', {name:'Endereço autorizado'})
  const label = page.getByRole('textbox', {name:'Nome do projeto'})
  await label.fill('Ateliê de teste')
  await label.press('Tab')
  await expect(address).toBeFocused()
  await address.fill('https://studio.example/path?token=fixture')
  await expect(address).toHaveCSS('outline-width', '3px')

  const colors = (locator: typeof address) => locator.evaluate(element => {
    const relative = (value: string) => {
      const rgb = value.match(/[0-9.]+/g)?.slice(0,3).map(Number) ?? []
      const channels = value.startsWith('color(srgb') ? rgb : rgb.map(channel => channel / 255)
      return channels.reduce((total, channel, index) => total + [0.2126,0.7152,0.0722][index]
        * (channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4), 0)
    }
    const style = getComputedStyle(element)
    const ratio = (a: string, b: string) => {
      const values = [relative(a), relative(b)].sort((x,y)=>y-x)
      return (values[0] + 0.05) / (values[1] + 0.05)
    }
    return {
      text:ratio(style.color,style.backgroundColor),
      border:ratio(style.borderTopColor,style.backgroundColor),
      outline:ratio(style.outlineColor,style.backgroundColor),
    }
  })
  for (const scheme of ['light','dark'] as const) {
    await page.emulateMedia({colorScheme:scheme, reducedMotion:'reduce'})
    const field = await colors(address)
    expect(field.text).toBeGreaterThanOrEqual(4.5)
    expect(field.border).toBeGreaterThanOrEqual(3)
    expect(field.outline).toBeGreaterThanOrEqual(3)
    const submit = page.getByRole('button', {name:'Salvar projeto'})
    expect((await colors(submit)).text).toBeGreaterThanOrEqual(4.5)
    await expect(submit).toHaveCSS('transition-duration','0s')
  }
  await address.press('Enter')
  const error = page.getByRole('alert')
  await expect(error).toContainText('escopo sem parâmetros')
  expect((await colors(error)).text).toBeGreaterThanOrEqual(4.5)
  await page.setViewportSize({width:320,height:812})
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320)
})
