import { request } from './revisoes'

export type Etapa = 'PLANEJAR' | 'ESCREVER' | 'REVISAR' | 'REESCREVER'
export type Perfil = { sub: string; nome: string; email: string; perfil: 'ESTUDANTE' | 'PROFESSOR'; termo_aceito_em: string | null }
export type Atividade = { id: string; turma_id: string; titulo: string; tema: string; genero: string; descricao: string; orientacoes: string; criterios_avaliacao: string; prazo: string; aceita_apos_prazo: boolean }
export type Conteudo = { planejamento: string; texto: string }
export type Versao = { numero: number; tipo: 'AUTOMATICA' | 'MARCADA'; etapa: Etapa; qtd_palavras: number; palavras_alteradas: number; criada_em: string }
export type Producao = { id: string; atividade_id: string; etapa_atual: Etapa; status: 'EM_ELABORACAO' | 'SUBMETIDA'; versao_final: number | null; atrasada: boolean; conteudo: Conteudo; ultima_versao: Versao | null }
export type Apoio = { id_interacao: string; status: 'PROCESSANDO' | 'CONCLUIDA' | 'INDISPONIVEL'; etapa: Etapa; categoria: string | null; versao_numero: number; orientacoes: { tipo: string; texto: string; inicio?: number; fim?: number }[] }
export type Comparacao = { de: number; para: number; trechos: { tipo: 'IGUAL' | 'INSERIDO' | 'REMOVIDO'; texto: string }[] }
export type Turma = { id: string; nome: string }
export type EstudanteMatriculado = { email: string }
export type Acompanhamento = { id: string | null; nome: string; status: string; etapa_atual: Etapa | null; submetida_em: string | null }
const enc = encodeURIComponent
export const meuPerfil = (token: string) => request<Perfil>('/eu', token)
export const aceitarTermo = (token: string) => request<{ aceito: boolean }>('/eu/termo', token, { method: 'POST', body: '{}' })
export const listarAtividades = (token: string) => request<Atividade[]>('/atividades', token)
export const iniciarProducao = (id: string, token: string) => request<{ id: string }>(`/atividades/${enc(id)}/producoes`, token, { method: 'POST', body: '{}' })
export const obterProducao = (id: string, token: string) => request<Producao>(`/producoes/${enc(id)}`, token)
export const listarVersoes = (id: string, token: string) => request<Versao[]>(`/producoes/${enc(id)}/versoes`, token)
export const obterVersao = (id: string, numero: number, token: string) => request<Versao & { conteudo: Conteudo }>(`/producoes/${enc(id)}/versoes/${numero}`, token)
export const salvarVersao = (id: string, conteudo: Conteudo, tipo: Versao['tipo'], token: string) => request<Versao>(`/producoes/${enc(id)}/versoes`, token, { method: 'POST', body: JSON.stringify({ ...conteudo, tipo }) })
export const mudarEtapa = (id: string, para: Etapa, conteudo: Conteudo, token: string) => request<{ etapa_atual: Etapa; versao: Versao }>(`/producoes/${enc(id)}/etapa`, token, { method: 'POST', body: JSON.stringify({ para, ...conteudo }) })
export const submeter = (id: string, conteudo: Conteudo, token: string) => request<{ status: string; versao_final: number }>(`/producoes/${enc(id)}/submissao`, token, { method: 'POST', body: JSON.stringify(conteudo) })
export const pedirApoio = (id: string, mensagem: string, trecho: string, conteudo: Conteudo, token: string) => request<{ id_interacao: string; status: string }>(`/producoes/${enc(id)}/apoios`, token, { method: 'POST', body: JSON.stringify({ mensagem, trecho_selecionado: trecho, ...conteudo }) })
export const listarApoios = (id: string, token: string) => request<Apoio[]>(`/producoes/${enc(id)}/apoios`, token)
export const comparar = (id: string, de: number, para: number, token: string) => request<Comparacao>(`/producoes/${enc(id)}/comparacao?de=${de}&para=${para}`, token)
export const registrarColagem = (id: string, trecho: string, token: string) => request<{ id: string }>(`/producoes/${enc(id)}/colagens`, token, { method: 'POST', body: JSON.stringify({ trecho }) })
export const listarTurmas = (token: string) => request<Turma[]>('/turmas', token)
export const criarTurma = (nome: string, token: string) => request<Turma>('/turmas', token, { method: 'POST', body: JSON.stringify({ nome }) })
export const listarEstudantes = (id: string, token: string) => request<EstudanteMatriculado[]>(`/turmas/${enc(id)}/estudantes`, token)
export const matricular = (id: string, email: string, token: string) => request<{ email: string }>(`/turmas/${enc(id)}/estudantes`, token, { method: 'POST', body: JSON.stringify({ email, consentimento_responsavel: true }) })
export const criarAtividade = (data: Omit<Atividade, 'id'>, token: string) => request<{ id: string }>('/atividades', token, { method: 'POST', body: JSON.stringify(data) })
export const acompanhamento = (id: string, token: string) => request<Acompanhamento[]>(`/atividades/${enc(id)}/acompanhamento`, token)
export type Indicadores = { tempo_por_etapa_segundos: Record<Etapa, number>; versoes: { etapa: Etapa; total: number; palavras_alteradas: number }[]; colagens: { etapa: Etapa; total: number }[]; apoios: { etapa: Etapa; categoria: string; total: number }[] }
export const obterIndicadores = (id: string, token: string) => request<Indicadores>(`/producoes/${enc(id)}/indicadores`, token)
