import type { Revisao } from '../api/revisoes'

export type Versao = Revisao & { criadaEm: string }

export const estado = (status: string) => status === 'CONCLUIDO' ? 'Revisão disponível' : status === 'ERRO' ? 'Não foi possível revisar' : 'Em análise'
