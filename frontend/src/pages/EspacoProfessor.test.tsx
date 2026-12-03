import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { EspacoProfessor } from './EspacoProfessor'
import * as api from '../api/processo'

vi.mock('../api/processo', () => ({
  listarTurmas: vi.fn(), listarEstudantes: vi.fn(), criarTurma: vi.fn(), matricular: vi.fn(),
  criarAtividade: vi.fn(), acompanhamento: vi.fn(), obterProducao: vi.fn(),
  listarVersoes: vi.fn(), obterVersao: vi.fn(), obterIndicadores: vi.fn(),
}))
const perfil: api.Perfil = { sub: 'prof', nome: 'Professora', email: 'prof@example.test', perfil: 'PROFESSOR', termo_aceito_em: null }
const atividade: api.Atividade = { id: 'a1', turma_id: 't1', titulo: 'Crônica da cidade', tema: 'Memória', genero: 'CRONICA', descricao: '', orientacoes: '', criterios_avaliacao: '', prazo: '2099-12-31T12:00:00Z', aceita_apos_prazo: false }
const atualizar = vi.fn(async () => {})

beforeEach(() => {
  vi.mocked(api.listarTurmas).mockResolvedValue([{ id: 't1', nome: '7º ano A' }])
  vi.mocked(api.listarEstudantes).mockResolvedValue([{ email: 'aluna@example.test' }])
  vi.mocked(api.matricular).mockResolvedValue({ email: 'novo@example.test' })
  vi.mocked(api.criarAtividade).mockResolvedValue({ id: 'a2' })
  vi.mocked(api.acompanhamento).mockResolvedValue([{ id: 'p1', nome: 'Aluna', status: 'EM_ELABORACAO', etapa_atual: 'ESCREVER', submetida_em: null }])
  vi.mocked(api.obterProducao).mockResolvedValue({ id: 'p1', atividade_id: 'a1', etapa_atual: 'ESCREVER', status: 'EM_ELABORACAO', versao_final: null, atrasada: false, conteudo: { planejamento: 'Meu plano', texto: 'Texto em andamento.' }, ultima_versao: null })
  vi.mocked(api.listarVersoes).mockResolvedValue([{ numero: 1, tipo: 'MARCADA', etapa: 'ESCREVER', qtd_palavras: 3, palavras_alteradas: 3, criada_em: '2026-12-01T12:00:00Z' }])
  vi.mocked(api.obterVersao).mockResolvedValue({ numero: 1, tipo: 'MARCADA', etapa: 'ESCREVER', qtd_palavras: 3, palavras_alteradas: 3, criada_em: '2026-12-01T12:00:00Z', conteudo: { planejamento: 'Meu plano', texto: 'Primeiro texto.' } })
  vi.mocked(api.obterIndicadores).mockResolvedValue({ tempo_por_etapa_segundos: { PLANEJAR: 0, ESCREVER: 0, REVISAR: 0, REESCREVER: 0 }, versoes: [{ etapa: 'ESCREVER', total: 1, palavras_alteradas: 3 }], apoios: [], colagens: [] })
})
afterEach(() => { cleanup(); vi.clearAllMocks() })

async function abrir() {
  render(<EspacoProfessor token="token" perfil={perfil} atividades={[atividade]} onAtualizar={atualizar} sair={vi.fn()} />)
  await screen.findByRole('option', { name: '7º ano A' })
  fireEvent.change(screen.getByLabelText('Turma selecionada'), { target: { value: 't1' } })
}

test('vincula estudante com consentimento e cria atividade para a turma escolhida', async () => {
  await abrir()
  expect(await screen.findByText('aluna@example.test')).toBeInTheDocument()
  fireEvent.change(screen.getByLabelText('E-mail do estudante'), { target: { value: 'novo@example.test' } })
  fireEvent.click(screen.getByLabelText(/Confirmo que o consentimento/))
  fireEvent.click(screen.getByRole('button', { name: 'Vincular estudante' }))
  await waitFor(() => expect(api.matricular).toHaveBeenCalledWith('t1', 'novo@example.test', 'token'))
  fireEvent.change(screen.getByLabelText('Título'), { target: { value: 'Nova crônica' } })
  fireEvent.change(screen.getByLabelText('Tema'), { target: { value: 'Bairro' } })
  fireEvent.change(screen.getByLabelText('Prazo'), { target: { value: '2099-12-31T12:00' } })
  fireEvent.change(screen.getByLabelText('Orientações para a escrita'), { target: { value: 'Observe a vizinhança.' } })
  fireEvent.click(screen.getByRole('button', { name: 'Publicar atividade' }))
  await waitFor(() => expect(api.criarAtividade).toHaveBeenCalledWith(expect.objectContaining({ turma_id: 't1', titulo: 'Nova crônica', tema: 'Bairro', orientacoes: 'Observe a vizinhança.', aceita_apos_prazo: false }), 'token'))
  expect(atualizar).toHaveBeenCalled()
})

test('mostra produção, indicadores e conteúdo da versão ao professor', async () => {
  await abrir()
  fireEvent.click(await screen.findByRole('button', { name: /Crônica da cidade/ }))
  fireEvent.click(await screen.findByRole('button', { name: /Aluna · Em Escrever/ }))
  expect(await screen.findByText('Texto em andamento.')).toBeInTheDocument()
  expect(screen.getByText('1 versões · 0 apoios · 0 colagens')).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: /Versão 1 · Escrever · Marcada/ }))
  expect(await screen.findByText('Primeiro texto.')).toBeInTheDocument()
  expect(api.obterVersao).toHaveBeenCalledWith('p1', 1, 'token')
})
