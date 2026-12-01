import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { HistoricoProcesso } from './HistoricoProcesso'
import * as api from '../api/processo'

vi.mock('../api/processo', () => ({ obterVersao: vi.fn(), comparar: vi.fn() }))
afterEach(() => { cleanup(); vi.clearAllMocks() })

const versoes: api.Versao[] = [
  { numero: 4, tipo: 'MARCADA', etapa: 'REESCREVER', qtd_palavras: 120, palavras_alteradas: 20, criada_em: '2026-12-01T14:00:00Z' },
  { numero: 3, tipo: 'AUTOMATICA', etapa: 'REVISAR', qtd_palavras: 110, palavras_alteradas: 10, criada_em: '2026-12-01T13:00:00Z' },
  { numero: 2, tipo: 'MARCADA', etapa: 'ESCREVER', qtd_palavras: 100, palavras_alteradas: 50, criada_em: '2026-12-01T12:00:00Z' },
  { numero: 1, tipo: 'AUTOMATICA', etapa: 'PLANEJAR', qtd_palavras: 0, palavras_alteradas: 0, criada_em: '2026-12-01T11:00:00Z' },
]

test('filtra o histórico por etapa e tipo sem limitar as versões disponíveis para comparação', () => {
  render(<HistoricoProcesso producaoId="p1" token="id" versoes={versoes} />)
  fireEvent.change(screen.getByLabelText('Filtrar por etapa'), { target: { value: 'REVISAR' } })
  fireEvent.change(screen.getByLabelText('Filtrar por tipo'), { target: { value: 'AUTOMATICA' } })
  expect(screen.getByRole('button', { name: /Versão 3 · Revisar/ })).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: /Versão 2 · Escrever/ })).not.toBeInTheDocument()
  expect(screen.getByLabelText('Primeira versão')).toHaveTextContent('Versão 1')
  expect(screen.getByLabelText('Segunda versão')).toHaveTextContent('Versão 4')
})

test('compara quaisquer duas versões, inclusive automáticas', async () => {
  vi.mocked(api.comparar).mockResolvedValue({ de: 1, para: 3, trechos: [
    { tipo: 'IGUAL', texto: 'Ideia' }, { tipo: 'INSERIDO', texto: 'nova' },
  ] })
  render(<HistoricoProcesso producaoId="p1" token="id" versoes={versoes} />)
  fireEvent.change(screen.getByLabelText('Primeira versão'), { target: { value: '1' } })
  fireEvent.change(screen.getByLabelText('Segunda versão'), { target: { value: '3' } })
  fireEvent.click(screen.getByRole('button', { name: 'Comparar versões' }))
  await waitFor(() => expect(api.comparar).toHaveBeenCalledWith('p1', 1, 3, 'id'))
  expect(await screen.findByText('Comparação das versões 1 e 3')).toBeInTheDocument()
})

test('sugere primeira versão marcada e versão submetida, permitindo trocar ambas', async () => {
  vi.mocked(api.comparar).mockResolvedValue({ de: 2, para: 4, trechos: [] })
  render(<HistoricoProcesso producaoId="p1" token="id" versoes={versoes} versaoFinal={4} />)
  expect(screen.getByLabelText('Primeira versão')).toHaveValue('2')
  expect(screen.getByLabelText('Segunda versão')).toHaveValue('4')
  fireEvent.click(screen.getByRole('button', { name: 'Comparar versões' }))
  await waitFor(() => expect(api.comparar).toHaveBeenCalledWith('p1', 2, 4, 'id'))
})

test('abre a versão indicada por uma orientação e destaca o trecho', async () => {
  vi.mocked(api.obterVersao).mockResolvedValue({ ...versoes[0], conteudo: { planejamento: '', texto: 'Texto com trecho.' } })
  render(<HistoricoProcesso producaoId="p1" token="id" versoes={versoes} destaque={{ numero: 4, inicio: 10, fim: 16 }} />)
  await waitFor(() => expect(api.obterVersao).toHaveBeenCalledWith('p1', 4, 'id'))
  expect(await screen.findByText('trecho')).toHaveProperty('tagName', 'MARK')
})
