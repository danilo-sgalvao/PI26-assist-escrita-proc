import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { conectar, type Sessao } from '../api/revisoes'
import * as api from '../api/processo'

const ETAPAS: api.Etapa[] = ['PLANEJAR', 'ESCREVER', 'REVISAR', 'REESCREVER']
const ROTULOS: Record<api.Etapa, string> = { PLANEJAR: 'Planejar', ESCREVER: 'Escrever', REVISAR: 'Revisar', REESCREVER: 'Reescrever' }
const VAZIO: api.Conteudo = { planejamento: '', texto: '' }
const erroDe = (error: unknown) => error instanceof Error ? error.message : 'Não foi possível concluir a operação.'

export function ProcessoEscrita({ sessao, sair }: { sessao: Sessao; sair: () => void }) {
  const token = sessao.idToken
  const [perfil, setPerfil] = useState<api.Perfil | null>(null)
  const [atividades, setAtividades] = useState<api.Atividade[]>([])
  const [atividade, setAtividade] = useState<api.Atividade | null>(null)
  const [producao, setProducao] = useState<api.Producao | null>(null)
  const [conteudo, setConteudo] = useState<api.Conteudo>(VAZIO)
  const conteudoRef = useRef(conteudo)
  const [versoes, setVersoes] = useState<api.Versao[]>([])
  const [apoios, setApoios] = useState<api.Apoio[]>([])
  const [pedido, setPedido] = useState('')
  const [trecho, setTrecho] = useState('')
  const [versaoExibida, setVersaoExibida] = useState<{ numero: number; conteudo: api.Conteudo; inicio?: number; fim?: number } | null>(null)
  const [comparacao, setComparacao] = useState<api.Comparacao | null>(null)
  const [mensagem, setMensagem] = useState('')
  const [erro, setErro] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const [salvoEm, setSalvoEm] = useState<string | null>(null)
  const saveLock = useRef<Promise<void> | null>(null)
  const ultimoSalvo = useRef(JSON.stringify(VAZIO))

  useEffect(() => {
    let active = true
    Promise.all([api.meuPerfil(token), api.listarAtividades(token)])
      .then(([user, activities]) => { if (active) { setPerfil(user); setAtividades(activities) } })
      .catch(error => { if (active) setErro(erroDe(error)) })
    return () => { active = false }
  }, [token])

  const atualizar = useCallback(async (id: string) => {
    const [prod, history, supports] = await Promise.all([
      api.obterProducao(id, token), api.listarVersoes(id, token), api.listarApoios(id, token),
    ])
    setProducao(prod)
    setConteudo(prod.conteudo)
    conteudoRef.current = prod.conteudo
    ultimoSalvo.current = JSON.stringify(prod.conteudo)
    setVersoes(history)
    setApoios(supports)
    setVersaoExibida(null)
    setComparacao(null)
  }, [token])

  const productionId = producao?.id
  useEffect(() => {
    if (!productionId) return
    const id = productionId
    let fechado = false
    let socket: WebSocket | null = null
    let retry: ReturnType<typeof setTimeout> | null = null
    function abrirSocket() {
      if (fechado) return
      try { socket = conectar(sessao.accessToken) } catch { return }
      if (!socket) return
      socket.onmessage = event => {
        try {
          const msg = JSON.parse(event.data)
          if (msg.tipo === 'APOIO_DISPONIVEL' && msg.id_producao === id) {
            void api.listarApoios(id, token).then(setApoios).catch(() => {})
          }
        } catch { /* Ignora mensagens fora do protocolo. */ }
      }
      socket.onerror = () => socket?.close()
      socket.onclose = () => { if (!fechado) retry = setTimeout(abrirSocket, 15000) }
    }
    abrirSocket()
    return () => { fechado = true; if (retry) clearTimeout(retry); socket?.close() }
  }, [productionId, sessao.accessToken, token])

  useEffect(() => {
    if (!producao || !apoios.some(a => a.status === 'PROCESSANDO')) return
    const timer = window.setInterval(() => {
      void api.listarApoios(producao.id, token).then(setApoios).catch(() => {})
    }, 10000)
    return () => window.clearInterval(timer)
  }, [producao, apoios, token])

  function alterar(name: keyof api.Conteudo, value: string) {
    const next = { ...conteudoRef.current, [name]: value }
    conteudoRef.current = next
    setConteudo(next)
  }

  async function abrir(act: api.Atividade) {
    setErro(''); setOcupado(true)
    try {
      if (producao && producao.status !== 'SUBMETIDA') await salvar()
      const created = await api.iniciarProducao(act.id, token)
      setAtividade(act)
      await atualizar(created.id)
    } catch (error) { setErro(erroDe(error)) } finally { setOcupado(false) }
  }

  async function salvar(tipo: api.Versao['tipo'] = 'AUTOMATICA') {
    if (!producao || producao.status === 'SUBMETIDA') return
    if (saveLock.current) await saveLock.current
    const data = conteudoRef.current
    const signature = JSON.stringify(data)
    if (tipo === 'AUTOMATICA' && signature === ultimoSalvo.current) return
    const task = (async () => {
      const version = await api.salvarVersao(producao.id, data, tipo, token)
      ultimoSalvo.current = signature
      setSalvoEm(new Date().toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' }))
      setVersoes(current => [version, ...current.filter(v => v.numero !== version.numero)])
    })()
    saveLock.current = task
    try { await task } finally { saveLock.current = null }
  }

  useEffect(() => {
    if (!producao || producao.status === 'SUBMETIDA') return
    const timer = window.setInterval(() => { void salvar().catch(error => setErro(erroDe(error))) }, 60000)
    return () => window.clearInterval(timer)
    // O intervalo usa as refs para ler o texto mais recente sem reiniciar a cada tecla.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [producao?.id, producao?.status, token])

  async function marcar() {
    setErro(''); setOcupado(true)
    try { await salvar('MARCADA') } catch (error) { setErro(erroDe(error)) } finally { setOcupado(false) }
  }

  async function transitar(para: api.Etapa) {
    if (!producao) return
    setErro(''); setOcupado(true)
    try {
      if (saveLock.current) await saveLock.current
      await api.mudarEtapa(producao.id, para, conteudoRef.current, token)
      await atualizar(producao.id)
      setMensagem(`Você está na etapa ${ROTULOS[para]}.`)
    } catch (error) { setErro(erroDe(error)) } finally { setOcupado(false) }
  }

  async function enviarApoio(e: FormEvent) {
    e.preventDefault()
    if (!producao) return
    setErro(''); setOcupado(true)
    try {
      if (saveLock.current) await saveLock.current
      await api.pedirApoio(producao.id, pedido, trecho, conteudoRef.current, token)
      setPedido(''); setTrecho('')
      setApoios(await api.listarApoios(producao.id, token))
      setMensagem('Pedido registrado. Você pode continuar escrevendo enquanto recebe apoio.')
    } catch (error) { setErro(erroDe(error)) } finally { setOcupado(false) }
  }

  async function entregar() {
    if (!producao) return
    setErro(''); setOcupado(true)
    try {
      if (saveLock.current) await saveLock.current
      await api.submeter(producao.id, conteudoRef.current, token)
      await atualizar(producao.id)
      setMensagem('Produção submetida. Seu processo e suas versões foram preservados.')
    } catch (error) { setErro(erroDe(error)) } finally { setOcupado(false) }
  }

  async function verVersao(numero: number, inicio?: number, fim?: number) {
    if (!producao) return
    try {
      const version = await api.obterVersao(producao.id, numero, token)
      setVersaoExibida({ numero, conteudo: version.conteudo, inicio, fim })
    } catch (error) { setErro(erroDe(error)) }
  }

  async function compararVersoes() {
    if (!producao) return
    const marked = versoes.filter(v => v.tipo === 'MARCADA').sort((a, b) => a.numero - b.numero)
    if (marked.length < 2) { setErro('Marque pelo menos duas versões para comparar.'); return }
    try { setComparacao(await api.comparar(producao.id, marked[0].numero, marked[marked.length - 1].numero, token)) }
    catch (error) { setErro(erroDe(error)) }
  }

  async function aoColar(e: React.ClipboardEvent<HTMLTextAreaElement>) {
    const pasted = e.clipboardData.getData('text/plain')
    if (producao && pasted) {
      try { await api.registrarColagem(producao.id, pasted.slice(0, 5000), token) }
      catch (error) { setErro(erroDe(error)) }
    }
  }

  if (!perfil) return <main className="processo-shell"><p>Carregando seu espaço de escrita…</p>{erro && <p role="alert" className="erro">{erro}</p>}</main>
  if (perfil.perfil === 'PROFESSOR') return <EspacoProfessor token={token} perfil={perfil} atividades={atividades} onAtualizar={() => void api.listarAtividades(token).then(setAtividades)} sair={sair} />

  const etapa = producao?.etapa_atual || 'PLANEJAR'
  const index = ETAPAS.indexOf(etapa)
  const bloqueado = ocupado || producao?.status === 'SUBMETIDA'
  return <div className="processo-shell">
    <header className="processo-header"><div><strong>entrelinhas</strong><small> Seu processo de escrita</small></div><button onClick={sair}>Sair</button></header>
    <main className="processo-main">
      <div className="processo-topo"><div><span className="eyebrow">ESCRITA COM AUTORIA</span><h1>Olá, {perfil.nome}.</h1><p>Planeje, escreva, revise e acompanhe como seu texto evolui.</p></div></div>
      {!perfil.termo_aceito_em && <section className="painel processo-card"><h2>Termo de ciência</h2><p>Leia o <a href="/termo-de-ciencia" target="_blank" rel="noreferrer">termo de ciência</a> antes de iniciar sua produção.</p><button className="botao-principal" onClick={() => void api.aceitarTermo(token).then(() => setPerfil({ ...perfil, termo_aceito_em: new Date().toISOString() })).catch(error => setErro(erroDe(error)))}>Li e aceito o termo</button></section>}
      <section className="painel processo-card"><h2>Atividades</h2>{atividades.length ? <div className="atividades-lista">{atividades.map(act => <button key={act.id} className={atividade?.id === act.id ? 'atividade-ativa' : ''} disabled={!perfil.termo_aceito_em || ocupado} onClick={() => void abrir(act)}><strong>{act.titulo}</strong><span>{act.tema} · Prazo: {new Date(act.prazo).toLocaleDateString('pt-BR')}</span></button>)}</div> : <p>Nenhuma atividade disponível para sua turma.</p>}</section>
      {producao && atividade && <>
        <section className="painel processo-card"><div className="processo-cabecalho"><div><span className="eyebrow">{atividade.genero.replace(/_/g, ' ')}</span><h2>{atividade.titulo}</h2><p>{atividade.descricao || atividade.tema}</p>{atividade.orientacoes && <p><strong>Orientações:</strong> {atividade.orientacoes}</p>}</div><span className="status-tag">{producao.status === 'SUBMETIDA' ? 'Submetida' : 'Em elaboração'}</span></div><ol className="etapas-lista">{ETAPAS.map((item, i) => <li key={item} className={item === etapa ? 'etapa-atual' : i < index ? 'etapa-concluida' : ''}><span>{i + 1}</span>{ROTULOS[item]}</li>)}</ol></section>
        <div className="processo-colunas"><div className="processo-principal">
          <section className="painel processo-card"><span className="eyebrow">ETAPA {index + 1} DE 4</span><h2>{ROTULOS[etapa]}</h2><p>{etapa === 'PLANEJAR' ? 'Organize as ideias antes de redigir.' : etapa === 'REVISAR' ? 'Leia seu texto e use as orientações para decidir o que mudar.' : etapa === 'REESCREVER' ? 'Faça sua versão final com suas próprias palavras.' : 'Desenvolva o texto a partir do planejamento.'}</p>
            <label htmlFor="planejamento">Planejamento</label><textarea id="planejamento" value={conteudo.planejamento} disabled={bloqueado} onChange={e => alterar('planejamento', e.target.value)} onPaste={e => void aoColar(e)} placeholder="Ideias, argumentos e organização do texto"/>
            <label htmlFor="texto-processo">Sua redação</label><textarea id="texto-processo" value={conteudo.texto} disabled={bloqueado} onChange={e => alterar('texto', e.target.value)} onPaste={e => void aoColar(e)} onSelect={e => { const target = e.currentTarget; setTrecho(target.value.slice(target.selectionStart, target.selectionEnd)) }} placeholder="Escreva aqui com sua própria voz"/>
            <div className="editor-acoes"><span>{conteudo.texto.trim() ? conteudo.texto.trim().split(/\s+/).length : 0} palavras · {salvoEm ? `Salvo às ${salvoEm}` : 'Salvamento automático a cada minuto'}</span><button disabled={bloqueado} onClick={() => void marcar()}>Marcar versão</button></div>
            <div className="editor-acoes"><button disabled={bloqueado || index === 0} onClick={() => void transitar(ETAPAS[index - 1])}>← Etapa anterior</button>{index < 3 ? <button className="botao-principal" disabled={bloqueado} onClick={() => void transitar(ETAPAS[index + 1])}>Avançar para {ROTULOS[ETAPAS[index + 1]]} →</button> : <button className="botao-principal" disabled={bloqueado || !conteudo.texto.trim()} onClick={() => void entregar()}>Submeter versão final →</button>}</div>
          </section>
          <section className="painel processo-card"><h2>Seu histórico</h2><p>Versões guardadas no servidor, disponíveis em qualquer dispositivo.</p>{versoes.length ? <ul className="historico-processo">{versoes.map(v => <li key={v.numero}><button onClick={() => void verVersao(v.numero)}>Versão {v.numero} · {ROTULOS[v.etapa]} · {v.tipo === 'MARCADA' ? 'Marcada' : 'Automática'} · {new Date(v.criada_em).toLocaleString('pt-BR')}</button></li>)}</ul> : <p>Seu primeiro salvamento aparecerá aqui.</p>}{versaoExibida && <div className="versao-leitura"><h3>Versão {versaoExibida.numero}</h3><p>{versaoExibida.inicio !== undefined && versaoExibida.fim !== undefined ? <>{versaoExibida.conteudo.texto.slice(0, versaoExibida.inicio)}<mark>{versaoExibida.conteudo.texto.slice(versaoExibida.inicio, versaoExibida.fim)}</mark>{versaoExibida.conteudo.texto.slice(versaoExibida.fim)}</> : versaoExibida.conteudo.texto || versaoExibida.conteudo.planejamento}</p><button onClick={() => setVersaoExibida(null)}>Fechar leitura</button></div>}<button disabled={versoes.filter(v => v.tipo === 'MARCADA').length < 2} onClick={() => void compararVersoes()}>Comparar primeira e última versão marcada</button>{comparacao && <div className="comparacao"><h3>Comparação de versões</h3><div className="comparacao-colunas"><div><strong>Versão {comparacao.de}</strong><p>{comparacao.trechos.filter(part => part.tipo !== 'INSERIDO').map((part, i) => <span key={i} className={`diff-${part.tipo.toLowerCase()}`}>{part.texto} </span>)}</p></div><div><strong>Versão {comparacao.para}</strong><p>{comparacao.trechos.filter(part => part.tipo !== 'REMOVIDO').map((part, i) => <span key={i} className={`diff-${part.tipo.toLowerCase()}`}>{part.texto} </span>)}</p></div></div></div>}</section>
        </div><aside className="processo-lateral"><section className="painel processo-card"><h2>Peça apoio</h2><p>O assistente orienta, mas não escreve por você.</p><form onSubmit={e => void enviarApoio(e)}><label htmlFor="pedido">Em que você precisa de ajuda?</label><textarea id="pedido" value={pedido} disabled={bloqueado} onChange={e => setPedido(e.target.value)} placeholder="Ex.: Como posso melhorar a ligação entre estes parágrafos?"/><small>{trecho ? `Trecho selecionado: ${trecho.slice(0, 80)}` : 'Você pode selecionar um trecho da redação.'}</small><button className="botao-principal" disabled={bloqueado || !pedido.trim()} type="submit">Enviar pedido</button></form></section><section className="painel processo-card"><h2>Orientações recebidas</h2><p>Geradas por IA e limitadas ao catálogo de orientações da equipe.</p>{apoios.length ? <ul className="apoios-lista">{apoios.map(a => <li key={a.id_interacao}><strong>{a.status === 'PROCESSANDO' ? 'Preparando orientação…' : a.status === 'INDISPONIVEL' ? 'Apoio indisponível' : 'Orientação disponível'}</strong>{a.orientacoes.map((item, i) => <div key={i}><p>{item.texto}</p>{item.inicio !== undefined && item.fim !== undefined && <button onClick={() => void verVersao(a.versao_numero, item.inicio, item.fim)}>Ver trecho na versão {a.versao_numero} ↗</button>}</div>)}</li>)}</ul> : <p>Seus pedidos aparecerão aqui.</p>}</section></aside></div>
      </>}
      {mensagem && <p role="status" className="processo-mensagem">{mensagem}</p>}{erro && <p role="alert" className="erro">{erro}</p>}
    </main>
  </div>
}

function EspacoProfessor({ token, perfil, atividades, onAtualizar, sair }: { token: string; perfil: api.Perfil; atividades: api.Atividade[]; onAtualizar: () => void; sair: () => void }) {
  const [turmas, setTurmas] = useState<{ id: string; nome: string }[]>([])
  const [nome, setNome] = useState('')
  const [turmaId, setTurmaId] = useState('')
  const [email, setEmail] = useState('')
  const [titulo, setTitulo] = useState('')
  const [tema, setTema] = useState('')
  const [genero, setGenero] = useState('ARTIGO_DE_OPINIAO')
  const [prazo, setPrazo] = useState('')
  const [alunos, setAlunos] = useState<{ id: string | null; nome: string; status: string; etapa_atual: api.Etapa | null }[]>([])
  const [erro, setErro] = useState('')
  const [mensagem, setMensagem] = useState('')
  const [consentimento, setConsentimento] = useState(false)
  const [detalhe, setDetalhe] = useState<api.Producao | null>(null)
  const [indicadores, setIndicadores] = useState<api.Indicadores | null>(null)
  useEffect(() => { void api.listarTurmas(token).then(setTurmas).catch(error => setErro(erroDe(error))) }, [token])
  async function executar(task: () => Promise<unknown>, success: string) {
    setErro(''); try { await task(); setMensagem(success) } catch (error) { setErro(erroDe(error)) }
  }
  return <div className="processo-shell"><header className="processo-header"><strong>entrelinhas · Professor</strong><button onClick={sair}>Sair</button></header><main className="processo-main"><h1>Olá, {perfil.nome}.</h1><p>Organize turmas e atividades e acompanhe o processo dos estudantes.</p><div className="processo-colunas"><div className="processo-principal"><section className="painel processo-card"><h2>Nova turma</h2><form onSubmit={e => { e.preventDefault(); void executar(async () => { const created = await api.criarTurma(nome, token); setTurmas([...turmas, created]); setNome('') }, 'Turma criada.') }}><label htmlFor="turma-nome">Nome da turma</label><input id="turma-nome" value={nome} onChange={e => setNome(e.target.value)} required/><button className="botao-principal">Criar turma</button></form></section><section className="painel processo-card"><h2>Nova atividade</h2><form onSubmit={e => { e.preventDefault(); void executar(async () => { await api.criarAtividade({ turma_id: turmaId, titulo, tema, genero, prazo: new Date(prazo).toISOString(), descricao: '', orientacoes: '', criterios_avaliacao: '', aceita_apos_prazo: true }, token); setTitulo(''); setTema(''); onAtualizar() }, 'Atividade criada.') }}><label htmlFor="atividade-turma">Turma</label><select id="atividade-turma" value={turmaId} onChange={e => setTurmaId(e.target.value)} required><option value="">Selecione</option>{turmas.map(t => <option key={t.id} value={t.id}>{t.nome}</option>)}</select><label htmlFor="atividade-titulo">Título</label><input id="atividade-titulo" value={titulo} onChange={e => setTitulo(e.target.value)} required/><label htmlFor="atividade-tema">Tema</label><input id="atividade-tema" value={tema} onChange={e => setTema(e.target.value)} required/><label htmlFor="atividade-genero">Gênero</label><select id="atividade-genero" value={genero} onChange={e => setGenero(e.target.value)}><option value="ARTIGO_DE_OPINIAO">Artigo de opinião</option><option value="CARTA_ARGUMENTATIVA">Carta argumentativa</option><option value="CONTO">Conto</option><option value="CRONICA">Crônica</option><option value="RELATO">Relato</option><option value="RESENHA">Resenha</option><option value="OUTRO">Outro</option></select><label htmlFor="atividade-prazo">Prazo</label><input id="atividade-prazo" type="datetime-local" value={prazo} onChange={e => setPrazo(e.target.value)} required/><button className="botao-principal">Criar atividade</button></form></section></div><aside className="processo-lateral"><section className="painel processo-card"><h2>Matricular estudante</h2><form onSubmit={e => { e.preventDefault(); void executar(async () => { await api.matricular(turmaId, email, token); setEmail(''); setConsentimento(false) }, 'Estudante matriculado.') }}><label htmlFor="matricula-turma">Turma</label><select id="matricula-turma" value={turmaId} onChange={e => setTurmaId(e.target.value)} required><option value="">Selecione</option>{turmas.map(t => <option key={t.id} value={t.id}>{t.nome}</option>)}</select><label htmlFor="matricula-email">E-mail</label><input id="matricula-email" type="email" value={email} onChange={e => setEmail(e.target.value)} required/><label className="consentimento"><input type="checkbox" checked={consentimento} onChange={e => setConsentimento(e.target.checked)} required/> Confirmo o consentimento do responsável</label><button className="botao-principal" disabled={!consentimento}>Matricular</button></form></section><section className="painel processo-card"><h2>Acompanhamento</h2>{atividades.map(act => <div key={act.id}><button onClick={() => void api.acompanhamento(act.id, token).then(setAlunos).catch(error => setErro(erroDe(error)))}>{act.titulo} ↗</button></div>)}<ul>{alunos.map(a => <li key={a.id || a.nome}><button disabled={!a.id} onClick={() => a.id && void Promise.all([api.obterProducao(a.id, token), api.obterIndicadores(a.id, token)]).then(([prod, stats]) => { setDetalhe(prod); setIndicadores(stats) }).catch(error => setErro(erroDe(error)))}>{a.nome} · {a.status} · {a.etapa_atual ? ROTULOS[a.etapa_atual] : 'Ainda não iniciou'} ↗</button></li>)}</ul>{detalhe && <div className="versao-leitura"><h3>Produção do estudante</h3><p>{detalhe.conteudo.texto || detalhe.conteudo.planejamento || 'Ainda sem texto.'}</p>{indicadores && <p>Versões: {indicadores.versoes.reduce((n, item) => n + item.total, 0)} · Apoios: {indicadores.apoios.reduce((n, item) => n + item.total, 0)} · Colagens: {indicadores.colagens.reduce((n, item) => n + item.total, 0)}</p>}</div>}</section></aside></div>{mensagem && <p role="status" className="processo-mensagem">{mensagem}</p>}{erro && <p role="alert" className="erro">{erro}</p>}</main></div>
}
