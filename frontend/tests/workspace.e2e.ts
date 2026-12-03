import {expect, test} from '@playwright/test'
import {mkdir} from 'node:fs/promises'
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
  await expect(page.getByRole('heading', {name:'Resolvidos 1'})).toBeVisible()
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
