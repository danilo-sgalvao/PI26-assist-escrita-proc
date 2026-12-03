import { fireEvent, render, screen, waitFor, cleanup } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { Escrita } from './Escrita'
import * as auth from '../api/revisoes'
import * as api from '../api/processo'

vi.mock('../api/revisoes', () => ({ entrar: vi.fn(), definirSenha: vi.fn(), conectar: vi.fn(() => null) }))
vi.mock('../api/processo', () => ({
  meuPerfil: vi.fn(), listarAtividades: vi.fn(), iniciarProducao: vi.fn(), obterProducao: vi.fn(),
  listarVersoes: vi.fn(), listarApoios: vi.fn(), salvarVersao: vi.fn(), mudarEtapa: vi.fn(),
  submeter: vi.fn(), aceitarTermo: vi.fn(), pedirApoio: vi.fn(), registrarColagem: vi.fn(),
  listarTurmas: vi.fn(), listarEstudantes: vi.fn(),
}))
afterEach(() => { cleanup(); vi.clearAllMocks() })
const atividade = { id: 'a1', turma_id: 't1', titulo: 'Texto de opinião', tema: 'Água', genero: 'ARTIGO_DE_OPINIAO', descricao: '', orientacoes: '', criterios_avaliacao: '', prazo: '2026-12-31T00:00:00Z', aceita_apos_prazo: true }
const producao = { id: 'p1', atividade_id: 'a1', etapa_atual: 'PLANEJAR' as const, status: 'EM_ELABORACAO' as const, versao_final: null, atrasada: false, conteudo: { planejamento: '', texto: '' }, ultima_versao: null }
function preparar() {
  vi.mocked(auth.entrar).mockResolvedValue({ sub: 'aluno', idToken: 'id', accessToken: 'access' })
  vi.mocked(api.meuPerfil).mockResolvedValue({ sub: 'aluno', nome: 'Aluno', email: 'aluno@exemplo.com', perfil: 'ESTUDANTE', termo_aceito_em: '2026-11-01T00:00:00Z' })
  vi.mocked(api.listarAtividades).mockResolvedValue([atividade])
  vi.mocked(api.iniciarProducao).mockResolvedValue({ id: 'p1' })
  vi.mocked(api.obterProducao).mockResolvedValue(producao)
  vi.mocked(api.listarVersoes).mockResolvedValue([])
  vi.mocked(api.listarApoios).mockResolvedValue([])
}
async function entrar() {
  render(<Escrita />)
  fireEvent.change(screen.getByLabelText('E-mail'), { target: { value: 'aluno@exemplo.com' } })
  fireEvent.change(screen.getByLabelText('Senha'), { target: { value: 'senha' } })
  fireEvent.click(screen.getByRole('button', { name: /entrar no meu espaço/i }))
  fireEvent.click(await screen.findByRole('button', { name: /Texto de opinião/i }))
  return screen.findByLabelText('Planejamento')
}

test('inicia produção e marca uma versão no servidor', async () => {
  preparar()
  vi.mocked(api.salvarVersao).mockResolvedValue({ numero: 1, tipo: 'MARCADA', etapa: 'PLANEJAR', qtd_palavras: 0, palavras_alteradas: 2, criada_em: '2026-12-01T00:00:00Z' })
  await entrar()
  fireEvent.change(screen.getByLabelText('Planejamento'), { target: { value: 'Ideia inicial' } })
  fireEvent.click(screen.getByRole('button', { name: 'Marcar versão' }))
  await waitFor(() => expect(api.salvarVersao).toHaveBeenCalledWith('p1', { planejamento: 'Ideia inicial', texto: '' }, 'MARCADA', 'id'))
  expect(await screen.findByText(/Versão 1 · Planejar/)).toBeInTheDocument()
})

test('avança de etapa com conteúdo atual e mantém o texto se falhar', async () => {
  preparar()
  vi.mocked(api.mudarEtapa).mockRejectedValue(new Error('Falha temporária.'))
  await entrar()
  fireEvent.change(screen.getByLabelText('Planejamento'), { target: { value: 'Minha ideia' } })
  fireEvent.click(screen.getByRole('button', { name: /Avançar para Escrever/ }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Falha temporária.')
  expect(screen.getByLabelText('Planejamento')).toHaveValue('Minha ideia')
})

test('permite definir nova senha no primeiro acesso', async () => {
  preparar()
  vi.mocked(auth.entrar).mockResolvedValue({ challengeSession: 'sessao', username: 'aluno' })
  vi.mocked(auth.definirSenha).mockResolvedValue({ sub: 'aluno', idToken: 'id', accessToken: 'access' })
  render(<Escrita />)
  fireEvent.change(screen.getByLabelText('E-mail'), { target: { value: 'aluno@exemplo.com' } })
  fireEvent.change(screen.getByLabelText('Senha'), { target: { value: 'temporaria' } })
  fireEvent.click(screen.getByRole('button', { name: /entrar no meu espaço/i }))
  fireEvent.change(await screen.findByLabelText('Nova senha'), { target: { value: 'novaSenha1!' } })
  fireEvent.click(screen.getByRole('button', { name: /definir senha e entrar/i }))
  expect(await screen.findByText('Texto de opinião')).toBeInTheDocument()
  expect(auth.definirSenha).toHaveBeenCalledWith({ challengeSession: 'sessao', username: 'aluno' }, 'novaSenha1!')
})

test('percorre as quatro etapas e submete a versão final', async () => {
  preparar()
  vi.mocked(api.obterProducao)
    .mockResolvedValueOnce(producao)
    .mockResolvedValueOnce({ ...producao, etapa_atual: 'ESCREVER', conteudo: { planejamento: 'Plano', texto: '' } })
    .mockResolvedValueOnce({ ...producao, etapa_atual: 'REVISAR', conteudo: { planejamento: 'Plano', texto: '' } })
    .mockResolvedValueOnce({ ...producao, etapa_atual: 'REESCREVER', conteudo: { planejamento: 'Plano', texto: '' } })
    .mockResolvedValueOnce({ ...producao, etapa_atual: 'REESCREVER', status: 'SUBMETIDA', versao_final: 4, conteudo: { planejamento: 'Plano', texto: 'Texto final.' } })
  vi.mocked(api.mudarEtapa).mockResolvedValue({ etapa_atual: 'ESCREVER', versao: { numero: 1, etapa: 'PLANEJAR', tipo: 'MARCADA', qtd_palavras: 0, palavras_alteradas: 1, criada_em: '2026-12-01T00:00:00Z' } })
  vi.mocked(api.submeter).mockResolvedValue({ status: 'SUBMETIDA', versao_final: 4 })
  await entrar()
  fireEvent.change(screen.getByLabelText('Planejamento'), { target: { value: 'Plano' } })
  fireEvent.click(screen.getByRole('button', { name: /Avançar para Escrever/ }))
  await screen.findByRole('button', { name: /Avançar para Revisar/ })
  fireEvent.click(screen.getByRole('button', { name: /Avançar para Revisar/ }))
  await screen.findByRole('button', { name: /Avançar para Reescrever/ })
  fireEvent.click(screen.getByRole('button', { name: /Avançar para Reescrever/ }))
  await screen.findByRole('button', { name: /Submeter versão final/ })
  fireEvent.change(screen.getByLabelText('Sua redação'), { target: { value: 'Texto final.' } })
  fireEvent.click(screen.getByRole('button', { name: /Submeter versão final/ }))
  await waitFor(() => expect(api.submeter).toHaveBeenCalledWith('p1', { planejamento: 'Plano', texto: 'Texto final.' }, 'id'))
  expect(await screen.findByText(/Produção submetida/)).toBeInTheDocument()
  expect(screen.getByLabelText('Sua redação')).toBeDisabled()
})

test('abre o espaço do professor após autenticação de perfil autorizado', async () => {
  preparar()
  vi.mocked(api.meuPerfil).mockResolvedValue({ sub: 'prof', nome: 'Professora', email: 'prof@example.test', perfil: 'PROFESSOR', termo_aceito_em: null })
  vi.mocked(api.listarTurmas).mockResolvedValue([])
  render(<Escrita />)
  fireEvent.change(screen.getByLabelText('E-mail'), { target: { value: 'prof@example.test' } })
  fireEvent.change(screen.getByLabelText('Senha'), { target: { value: 'senha' } })
  fireEvent.click(screen.getByRole('button', { name: /entrar no meu espaço/i }))
  expect(await screen.findByRole('heading', { name: 'Suas turmas' })).toBeInTheDocument()
  expect(screen.queryByRole('heading', { name: 'Seu histórico' })).not.toBeInTheDocument()
})
