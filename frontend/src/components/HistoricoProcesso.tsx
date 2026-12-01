import { useEffect, useState } from 'react'
import * as api from '../api/processo'

const ETAPAS: api.Etapa[] = ['PLANEJAR', 'ESCREVER', 'REVISAR', 'REESCREVER']
const ROTULOS: Record<api.Etapa, string> = {
  PLANEJAR: 'Planejar', ESCREVER: 'Escrever', REVISAR: 'Revisar', REESCREVER: 'Reescrever',
}

export type DestaqueVersao = { numero: number; inicio?: number; fim?: number }

type Props = {
  producaoId: string
  token: string
  versoes: api.Versao[]
  versaoFinal?: number | null
  destaque?: DestaqueVersao | null
}

export function HistoricoProcesso({ producaoId, token, versoes, versaoFinal, destaque }: Props) {
  const [etapa, setEtapa] = useState<api.Etapa | ''>('')
  const [tipo, setTipo] = useState<api.Versao['tipo'] | ''>('')
  const [de, setDe] = useState('')
  const [para, setPara] = useState('')
  const [versaoExibida, setVersaoExibida] = useState<(api.Versao & { conteudo: api.Conteudo; inicio?: number; fim?: number }) | null>(null)
  const [comparacao, setComparacao] = useState<api.Comparacao | null>(null)
  const [erro, setErro] = useState('')
  const [ocupado, setOcupado] = useState(false)

  const ordenadas = [...versoes].sort((a, b) => a.numero - b.numero)
  const marcadas = ordenadas.filter(v => v.tipo === 'MARCADA')
  const final = ordenadas.find(v => v.numero === versaoFinal)
    || marcadas[marcadas.length - 1] || ordenadas[ordenadas.length - 1]
  const primeira = marcadas.find(v => v.numero !== final?.numero)
    || ordenadas.find(v => v.numero !== final?.numero)
  const numeros = new Set(versoes.map(v => v.numero))
  const numeroDe = de && numeros.has(Number(de)) ? Number(de) : primeira?.numero
  const numeroPara = para && numeros.has(Number(para)) ? Number(para) : final?.numero
  const filtradas = versoes.filter(v => (!etapa || v.etapa === etapa) && (!tipo || v.tipo === tipo))

  useEffect(() => {
    if (!destaque) return
    let ativo = true
    api.obterVersao(producaoId, destaque.numero, token)
      .then(version => {
        if (ativo) {
          setVersaoExibida({ ...version, inicio: destaque.inicio, fim: destaque.fim })
          setErro('')
        }
      })
      .catch(error => { if (ativo) setErro(error instanceof Error ? error.message : 'Não foi possível abrir a versão.') })
    return () => { ativo = false }
  }, [destaque, producaoId, token])

  async function abrir(numero: number) {
    setErro('')
    try { setVersaoExibida(await api.obterVersao(producaoId, numero, token)) }
    catch (error) { setErro(error instanceof Error ? error.message : 'Não foi possível abrir a versão.') }
  }

  async function comparar() {
    if (numeroDe === undefined || numeroPara === undefined || numeroDe === numeroPara) return
    setErro(''); setOcupado(true); setComparacao(null)
    try { setComparacao(await api.comparar(producaoId, numeroDe, numeroPara, token)) }
    catch (error) { setErro(error instanceof Error ? error.message : 'Não foi possível comparar as versões.') }
    finally { setOcupado(false) }
  }

  return <section className="painel processo-card">
    <h2>Histórico de versões</h2>
    <p>Consulte versões salvas e compare qualquer par, inclusive versões automáticas.</p>
    <div className="historico-controles">
      <div><label htmlFor={`etapa-${producaoId}`}>Filtrar por etapa</label><select id={`etapa-${producaoId}`} value={etapa} onChange={event => setEtapa(event.target.value as api.Etapa | '')}><option value="">Todas as etapas</option>{ETAPAS.map(item => <option key={item} value={item}>{ROTULOS[item]}</option>)}</select></div>
      <div><label htmlFor={`tipo-${producaoId}`}>Filtrar por tipo</label><select id={`tipo-${producaoId}`} value={tipo} onChange={event => setTipo(event.target.value as api.Versao['tipo'] | '')}><option value="">Todos os tipos</option><option value="AUTOMATICA">Automática</option><option value="MARCADA">Marcada</option></select></div>
    </div>
    {filtradas.length ? <ul className="historico-processo">{filtradas.map(v => <li key={v.numero}><button type="button" onClick={() => void abrir(v.numero)}>Versão {v.numero} · {ROTULOS[v.etapa]} · {v.tipo === 'MARCADA' ? 'Marcada' : 'Automática'} · {new Date(v.criada_em).toLocaleString('pt-BR')}</button></li>)}</ul> : <p>{versoes.length ? 'Nenhuma versão corresponde aos filtros.' : 'Nenhuma versão salva ainda.'}</p>}
    {versaoExibida && <div className="versao-leitura"><h3>Versão {versaoExibida.numero}</h3><p>{versaoExibida.inicio !== undefined && versaoExibida.fim !== undefined ? <>{versaoExibida.conteudo.texto.slice(0, versaoExibida.inicio)}<mark>{versaoExibida.conteudo.texto.slice(versaoExibida.inicio, versaoExibida.fim)}</mark>{versaoExibida.conteudo.texto.slice(versaoExibida.fim)}</> : versaoExibida.conteudo.texto || versaoExibida.conteudo.planejamento}</p><button type="button" onClick={() => setVersaoExibida(null)}>Fechar leitura</button></div>}
    <div className="historico-controles">
      <div><label htmlFor={`de-${producaoId}`}>Primeira versão</label><select id={`de-${producaoId}`} value={numeroDe ?? ''} onChange={event => { setDe(event.target.value); setComparacao(null) }} disabled={versoes.length < 2}>{ordenadas.map(v => <option key={v.numero} value={v.numero}>Versão {v.numero} · {ROTULOS[v.etapa]} · {v.tipo === 'MARCADA' ? 'Marcada' : 'Automática'}</option>)}</select></div>
      <div><label htmlFor={`para-${producaoId}`}>Segunda versão</label><select id={`para-${producaoId}`} value={numeroPara ?? ''} onChange={event => { setPara(event.target.value); setComparacao(null) }} disabled={versoes.length < 2}>{ordenadas.map(v => <option key={v.numero} value={v.numero}>Versão {v.numero} · {ROTULOS[v.etapa]} · {v.tipo === 'MARCADA' ? 'Marcada' : 'Automática'}</option>)}</select></div>
    </div>
    <button type="button" className="botao-comparar" disabled={ocupado || versoes.length < 2 || numeroDe === numeroPara} onClick={() => void comparar()}>Comparar versões</button>
    {versoes.length >= 2 && numeroDe === numeroPara && <p>Escolha duas versões diferentes.</p>}
    {erro && <p role="alert" className="erro">{erro}</p>}
    {comparacao && comparacao.de === numeroDe && comparacao.para === numeroPara && <div className="comparacao"><h3>Comparação das versões {comparacao.de} e {comparacao.para}</h3><div className="comparacao-colunas"><div><strong>Versão {comparacao.de}</strong><p>{comparacao.trechos.filter(part => part.tipo !== 'INSERIDO').map((part, i) => <span key={i} className={`diff-${part.tipo.toLowerCase()}`}>{part.texto} </span>)}</p></div><div><strong>Versão {comparacao.para}</strong><p>{comparacao.trechos.filter(part => part.tipo !== 'REMOVIDO').map((part, i) => <span key={i} className={`diff-${part.tipo.toLowerCase()}`}>{part.texto} </span>)}</p></div></div></div>}
  </section>
}
