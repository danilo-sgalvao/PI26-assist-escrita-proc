import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { ProcessoEscrita } from './ProcessoEscrita'
import * as api from '../api/processo'

vi.mock('../api/revisoes', () => ({ conectar: vi.fn(() => null) }))
vi.mock('../api/processo', () => ({
  meuPerfil: vi.fn(), listarAtividades: vi.fn(), listarTurmas: vi.fn(), acompanhamento: vi.fn(),
  obterProducao: vi.fn(), obterIndicadores: vi.fn(), listarVersoes: vi.fn(), comparar: vi.fn(),
}))
afterEach(() => { cleanup(); vi.clearAllMocks() })

test('professor consulta histórico do estudante e compara versões automáticas', async () => {
  vi.mocked(api.meuPerfil).mockResolvedValue({ sub: 'prof', nome: 'Professora', email: 'prof@exemplo.com', perfil: 'PROFESSOR', termo_aceito_em: null })
  vi.mocked(api.listarAtividades).mockResolvedValue([{ id: 'a1', turma_id: 't1', titulo: 'Atividade 1', tema: 'Tema', genero: 'CONTO', descricao: '', orientacoes: '', criterios_avaliacao: '', prazo: '2026-12-31T00:00:00Z', aceita_apos_prazo: true }])
  vi.mocked(api.listarTurmas).mockResolvedValue([{ id: 't1', nome: 'Turma 1' }])
  vi.mocked(api.acompanhamento).mockResolvedValue([{ id: 'p1', nome: 'Ana', status: 'EM_ELABORACAO', etapa_atual: 'ESCREVER' }])
  vi.mocked(api.obterProducao).mockResolvedValue({ id: 'p1', atividade_id: 'a1', etapa_atual: 'ESCREVER', status: 'EM_ELABORACAO', versao_final: null, atrasada: false, conteudo: { planejamento: '', texto: 'Texto' }, ultima_versao: null })
  vi.mocked(api.obterIndicadores).mockResolvedValue({ tempo_por_etapa_segundos: { PLANEJAR: 0, ESCREVER: 0, REVISAR: 0, REESCREVER: 0 }, versoes: [], colagens: [], apoios: [] })
  vi.mocked(api.listarVersoes).mockResolvedValue([
    { numero: 2, tipo: 'AUTOMATICA', etapa: 'ESCREVER', qtd_palavras: 2, palavras_alteradas: 1, criada_em: '2026-12-01T12:00:00Z' },
    { numero: 1, tipo: 'AUTOMATICA', etapa: 'PLANEJAR', qtd_palavras: 1, palavras_alteradas: 1, criada_em: '2026-12-01T11:00:00Z' },
  ])
  vi.mocked(api.comparar).mockResolvedValue({ de: 1, para: 2, trechos: [{ tipo: 'INSERIDO', texto: 'novo' }] })

  render(<ProcessoEscrita sessao={{ sub: 'prof', idToken: 'id', accessToken: 'access' }} sair={() => {}} />)
  fireEvent.click(await screen.findByRole('button', { name: /Atividade 1/ }))
  fireEvent.click(await screen.findByRole('button', { name: /Ana · EM_ELABORACAO/ }))
  expect(await screen.findByRole('heading', { name: 'Histórico de versões' })).toBeInTheDocument()
  fireEvent.change(screen.getByLabelText('Filtrar por etapa'), { target: { value: 'PLANEJAR' } })
  expect(screen.getByRole('button', { name: /Versão 1 · Planejar/ })).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: /Versão 2 · Escrever/ })).not.toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Comparar versões' }))
  await waitFor(() => expect(api.comparar).toHaveBeenCalledWith('p1', 1, 2, 'id'))
})
