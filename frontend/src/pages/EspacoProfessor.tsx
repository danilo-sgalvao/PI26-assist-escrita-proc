import { useEffect, useState, type FormEvent } from 'react'
import * as api from '../api/processo'

const ROTULOS: Record<api.Etapa, string> = { PLANEJAR: 'Planejar', ESCREVER: 'Escrever', REVISAR: 'Revisar', REESCREVER: 'Reescrever' }
const erroDe = (error: unknown) => error instanceof Error ? error.message : 'Não foi possível concluir a operação.'
const total = (items: { total: number }[]) => items.reduce((sum, item) => sum + item.total, 0)
const dataLocal = (value: string) => new Date(value).toLocaleString('pt-BR')

type Props = {
  token: string
  perfil: api.Perfil
  atividades: api.Atividade[]
  onAtualizar: () => Promise<void>
  sair: () => void
}

export function EspacoProfessor({ token, perfil, atividades, onAtualizar, sair }: Props) {
  const [turmas, setTurmas] = useState<api.Turma[]>([])
  const [turmaId, setTurmaId] = useState('')
  const [estudantes, setEstudantes] = useState<api.EstudanteMatriculado[]>([])
  const [nomeTurma, setNomeTurma] = useState('')
  const [email, setEmail] = useState('')
  const [consentimento, setConsentimento] = useState(false)
  const [titulo, setTitulo] = useState('')
  const [tema, setTema] = useState('')
  const [genero, setGenero] = useState('ARTIGO_DE_OPINIAO')
  const [descricao, setDescricao] = useState('')
  const [orientacoes, setOrientacoes] = useState('')
  const [criterios, setCriterios] = useState('')
  const [prazo, setPrazo] = useState('')
  const [aceitaAposPrazo, setAceitaAposPrazo] = useState(false)
  const [atividadeId, setAtividadeId] = useState('')
  const [alunos, setAlunos] = useState<api.Acompanhamento[]>([])
  const [alunoId, setAlunoId] = useState<string | null>(null)
  const [detalhe, setDetalhe] = useState<api.Producao | null>(null)
  const [versoes, setVersoes] = useState<api.Versao[]>([])
  const [versaoAberta, setVersaoAberta] = useState<(api.Versao & { conteudo: api.Conteudo }) | null>(null)
  const [indicadores, setIndicadores] = useState<api.Indicadores | null>(null)
  const [carregando, setCarregando] = useState(false)
  const [ocupado, setOcupado] = useState(false)
  const [erro, setErro] = useState('')
  const [mensagem, setMensagem] = useState('')

  useEffect(() => {
    let ativo = true
    api.listarTurmas(token).then(result => {
      if (ativo) setTurmas(result)
    }).catch(error => { if (ativo) setErro(erroDe(error)) })
    return () => { ativo = false }
  }, [token])

  useEffect(() => {
    if (!turmaId) { setEstudantes([]); return }
    let ativo = true
    api.listarEstudantes(turmaId, token).then(result => {
      if (ativo) setEstudantes(result)
    }).catch(error => { if (ativo) setErro(erroDe(error)) })
    return () => { ativo = false }
  }, [turmaId, token])

  async function executar(task: () => Promise<void>, success: string) {
    setErro(''); setMensagem(''); setOcupado(true)
    try { await task(); setMensagem(success) }
    catch (error) { setErro(erroDe(error)) }
    finally { setOcupado(false) }
  }

  function selecionarTurma(id: string) {
    setTurmaId(id); setAtividadeId(''); setAlunos([]); setAlunoId(null)
    setDetalhe(null); setVersoes([]); setVersaoAberta(null); setIndicadores(null)
  }

  async function criarTurma(event: FormEvent) {
    event.preventDefault()
    await executar(async () => {
      const criada = await api.criarTurma(nomeTurma.trim(), token)
      setTurmas(current => [...current, criada].sort((a, b) => a.nome.localeCompare(b.nome)))
      selecionarTurma(criada.id)
      setNomeTurma('')
    }, 'Turma criada.')
  }

  async function vincularEstudante(event: FormEvent) {
    event.preventDefault()
    if (!turmaId || !consentimento) return
    await executar(async () => {
      await api.matricular(turmaId, email.trim(), token)
      setEstudantes(await api.listarEstudantes(turmaId, token))
      if (atividadeId) setAlunos(await api.acompanhamento(atividadeId, token))
      setEmail(''); setConsentimento(false)
    }, 'Estudante vinculado à turma.')
  }

  async function criarAtividade(event: FormEvent) {
    event.preventDefault()
    if (!turmaId || !prazo) return
    await executar(async () => {
      await api.criarAtividade({
        turma_id: turmaId, titulo: titulo.trim(), tema: tema.trim(), genero,
        descricao: descricao.trim(), orientacoes: orientacoes.trim(),
        criterios_avaliacao: criterios.trim(), prazo: new Date(prazo).toISOString(),
        aceita_apos_prazo: aceitaAposPrazo,
      }, token)
      await onAtualizar()
      setTitulo(''); setTema(''); setDescricao(''); setOrientacoes(''); setCriterios(''); setPrazo('')
    }, 'Atividade criada e disponível para a turma.')
  }

  async function selecionarAtividade(id: string) {
    setAtividadeId(id); setAlunoId(null); setDetalhe(null); setVersoes([])
    setVersaoAberta(null); setIndicadores(null); setErro(''); setCarregando(true)
    try { setAlunos(await api.acompanhamento(id, token)) }
    catch (error) { setErro(erroDe(error)); setAlunos([]) }
    finally { setCarregando(false) }
  }

  async function abrirProducao(id: string) {
    setAlunoId(id); setDetalhe(null); setVersoes([]); setVersaoAberta(null)
    setIndicadores(null); setErro(''); setCarregando(true)
    try {
      const [producao, history, stats] = await Promise.all([
        api.obterProducao(id, token), api.listarVersoes(id, token), api.obterIndicadores(id, token),
      ])
      setDetalhe(producao); setVersoes(history); setIndicadores(stats)
    } catch (error) { setErro(erroDe(error)) }
    finally { setCarregando(false) }
  }

  async function abrirVersao(numero: number) {
    if (!alunoId) return
    setErro('')
    try { setVersaoAberta(await api.obterVersao(alunoId, numero, token)) }
    catch (error) { setErro(erroDe(error)) }
  }

  const atividadesDaTurma = atividades.filter(item => item.turma_id === turmaId)
  const atividadeAtual = atividades.find(item => item.id === atividadeId)
  const alunoAtual = alunos.find(item => item.id === alunoId)

  return <div className="processo-shell">
    <header className="processo-header"><div><strong>entrelinhas</strong><small> Espaço do professor</small></div><button onClick={sair}>Sair</button></header>
    <main className="processo-main professor-main">
      <div className="processo-topo"><span className="eyebrow">ACOMPANHAMENTO PEDAGÓGICO</span><h1>Olá, {perfil.nome}.</h1><p>Organize atividades e acompanhe o processo de escrita da sua turma.</p></div>
      {mensagem && <p role="status" className="processo-mensagem">{mensagem}</p>}
      {erro && <p role="alert" className="erro">{erro}</p>}
      <div className="professor-grid">
        <div>
          <section className="painel processo-card">
            <h2>Suas turmas</h2>
            <label htmlFor="professor-turma">Turma selecionada</label>
            <select id="professor-turma" value={turmaId} onChange={event => selecionarTurma(event.target.value)}>
              <option value="">Selecione uma turma</option>
              {turmas.map(turma => <option key={turma.id} value={turma.id}>{turma.nome}</option>)}
            </select>
            {!turmas.length && <p>Crie a primeira turma para começar.</p>}
            <form onSubmit={event => void criarTurma(event)}>
              <label htmlFor="professor-nova-turma">Criar nova turma</label>
              <input id="professor-nova-turma" value={nomeTurma} onChange={event => setNomeTurma(event.target.value)} maxLength={200} placeholder="Ex.: 7º ano A" required />
              <button className="botao-principal" disabled={ocupado}>Criar turma</button>
            </form>
          </section>
          {turmaId && <section className="painel processo-card">
            <h2>Vincular estudantes</h2>
            <p>O estudante precisa ter acesso ao aplicativo com o mesmo e-mail informado aqui.</p>
            <form onSubmit={event => void vincularEstudante(event)}>
              <label htmlFor="professor-email">E-mail do estudante</label>
              <input id="professor-email" type="email" value={email} onChange={event => setEmail(event.target.value)} placeholder="estudante@exemplo.com" required />
              <label className="professor-checkbox"><input type="checkbox" checked={consentimento} onChange={event => setConsentimento(event.target.checked)} required /> Confirmo que o consentimento do responsável foi obtido.</label>
              <button className="botao-principal" disabled={ocupado || !consentimento}>Vincular estudante</button>
            </form>
            <h3>Estudantes vinculados ({estudantes.length})</h3>
            {estudantes.length ? <ul className="professor-lista">{estudantes.map(estudante => <li key={estudante.email}>{estudante.email}</li>)}</ul> : <p>Nenhum estudante vinculado a esta turma.</p>}
          </section>}
        </div>
        <div>
          {turmaId ? <>
            <section className="painel processo-card">
              <h2>Criar atividade</h2>
              <form onSubmit={event => void criarAtividade(event)}>
                <label htmlFor="professor-titulo">Título</label><input id="professor-titulo" value={titulo} onChange={event => setTitulo(event.target.value)} maxLength={5000} required />
                <label htmlFor="professor-tema">Tema</label><input id="professor-tema" value={tema} onChange={event => setTema(event.target.value)} maxLength={5000} required />
                <div className="professor-form-grid"><div><label htmlFor="professor-genero">Gênero textual</label><select id="professor-genero" value={genero} onChange={event => setGenero(event.target.value)}><option value="ARTIGO_DE_OPINIAO">Artigo de opinião</option><option value="CARTA_ARGUMENTATIVA">Carta argumentativa</option><option value="CONTO">Conto</option><option value="CRONICA">Crônica</option><option value="RELATO">Relato</option><option value="RESENHA">Resenha</option><option value="OUTRO">Outro</option></select></div><div><label htmlFor="professor-prazo">Prazo</label><input id="professor-prazo" type="datetime-local" value={prazo} onChange={event => setPrazo(event.target.value)} required /></div></div>
                <label htmlFor="professor-descricao">Descrição</label><textarea id="professor-descricao" value={descricao} onChange={event => setDescricao(event.target.value)} maxLength={5000} />
                <label htmlFor="professor-orientacoes">Orientações para a escrita</label><textarea id="professor-orientacoes" value={orientacoes} onChange={event => setOrientacoes(event.target.value)} maxLength={5000} />
                <label htmlFor="professor-criterios">Critérios de avaliação</label><textarea id="professor-criterios" value={criterios} onChange={event => setCriterios(event.target.value)} maxLength={5000} />
                <label className="professor-checkbox"><input type="checkbox" checked={aceitaAposPrazo} onChange={event => setAceitaAposPrazo(event.target.checked)} /> Permitir entrega após o prazo</label>
                <button className="botao-principal" disabled={ocupado}>Publicar atividade</button>
              </form>
            </section>
            <section className="painel processo-card">
              <h2>Acompanhar escrita</h2>
              {atividadesDaTurma.length ? <div className="atividades-lista">{atividadesDaTurma.map(item => <button key={item.id} className={atividadeId === item.id ? 'atividade-ativa' : ''} onClick={() => void selecionarAtividade(item.id)}><strong>{item.titulo}</strong><span>{item.tema} · Prazo: {dataLocal(item.prazo)}</span></button>)}</div> : <p>Crie uma atividade para acompanhar as produções.</p>}
              {atividadeAtual && <div className="professor-acompanhamento"><h3>{atividadeAtual.titulo}</h3>{carregando && <p role="status">Carregando acompanhamento…</p>}{!carregando && (alunos.length ? <ul className="professor-lista">{alunos.map(aluno => <li key={aluno.nome}><button disabled={!aluno.id} onClick={() => aluno.id && void abrirProducao(aluno.id)}>{aluno.nome} · {aluno.status === 'NAO_INICIADA' ? 'Ainda não iniciou' : aluno.status === 'SUBMETIDA' ? 'Submetida' : `Em ${aluno.etapa_atual ? ROTULOS[aluno.etapa_atual] : 'elaboração'}`}{aluno.id ? ' →' : ''}</button></li>)}</ul> : <p>Nenhum estudante vinculado a esta atividade.</p>)}
              {detalhe && <div className="professor-detalhe"><h3>Produção de {alunoAtual?.nome}</h3><p>Etapa: {ROTULOS[detalhe.etapa_atual]} · {detalhe.status === 'SUBMETIDA' ? 'Submetida' : 'Em elaboração'}</p><h4>Planejamento</h4><p className="professor-texto">{detalhe.conteudo.planejamento || 'Ainda sem planejamento.'}</p><h4>Texto atual</h4><p className="professor-texto">{detalhe.conteudo.texto || 'Ainda sem texto.'}</p>{indicadores && <p className="professor-indicadores">{total(indicadores.versoes)} versões · {total(indicadores.apoios)} apoios · {total(indicadores.colagens)} colagens</p>}<h4>Histórico de versões</h4>{versoes.length ? <ul className="professor-lista">{versoes.map(versao => <li key={versao.numero}><button onClick={() => void abrirVersao(versao.numero)}>Versão {versao.numero} · {ROTULOS[versao.etapa]} · {versao.tipo === 'MARCADA' ? 'Marcada' : 'Automática'} · {dataLocal(versao.criada_em)}</button></li>)}</ul> : <p>Ainda não há versões salvas.</p>}{versaoAberta && <div className="versao-leitura"><h4>Versão {versaoAberta.numero}</h4><p className="professor-texto">{versaoAberta.conteudo.texto || versaoAberta.conteudo.planejamento || 'Versão vazia.'}</p><button onClick={() => setVersaoAberta(null)}>Fechar versão</button></div>}</div>}</div>}
            </section>
          </> : <section className="painel processo-card"><h2>Comece pela turma</h2><p>Selecione ou crie uma turma para vincular estudantes e publicar atividades.</p></section>}
        </div>
      </div>
    </main>
  </div>
}
