import {describe, expect, it} from 'vitest'
import {active, filterFindings, metricText} from '../src/model'
import type {Finding} from '../src/model'

const entries: Finding[] = [
  {rule:'seo.title',category:'SEO',state:'Aprovado',title:'Título',severity:'informativa',evidence:'Ateliê',resource:'documento',recommendation:'',client:'',limitation:''},
  {rule:'a11y.alt',category:'Acessibilidade',state:'Problema observado',title:'Alt',severity:'média',evidence:'Imagem',resource:'documento',recommendation:'',client:'',limitation:''},
]

describe('apresentação de auditorias', () => {
  it('filtra por categoria e estado e retorna lista vazia quando não há correspondência', () => {
    expect(filterFindings(entries,'','')).toEqual(entries)
    expect(filterFindings(entries,'Acessibilidade','Problema observado')).toEqual([entries[1]])
    expect(filterFindings(entries,'SEO','Problema observado')).toEqual([])
  })
  it('distingue zero observado de métrica ausente', () => {
    expect(metricText(undefined)).toBe('—')
    expect(metricText({value:0,unit:'ms'})).toBe('0 ms')
  })
  it('ordena as etapas reais de progresso', () => {
    expect(active).toEqual(['Aguardando','Validando destino','Coletando dados','Analisando','Finalizando'])
  })
})
