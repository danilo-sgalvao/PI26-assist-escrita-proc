import { estado, type Versao } from './versoes'

type Props = { versoes: Versao[]; selecionada: string | null; onSelecionar: (id: string) => void }

export function HistoricoVersoes({ versoes, selecionada, onSelecionar }: Props) {
  return (
    <section id="versoes" className="painel versoes">
      <div className="versoes-topo">
        <div>
          <div className="numero-secao">03 / ACOMPANHAR</div>
          <h2>Suas versões</h2>
        </div>
        <span className="contador">{String(versoes.length).padStart(2, '0')}</span>
      </div>
      {versoes.length ? (
        <ul className="lista-versoes">
          {versoes.map((v, i) => (
            <li key={v.id_producao}>
              <button className={v.id_producao === selecionada ? 'versao-ativa' : ''} onClick={() => onSelecionar(v.id_producao)}>
                <span className="versao-numero">{String(versoes.length - i).padStart(2, '0')}</span>
                <span>
                  <strong>Versão {versoes.length - i}</strong>
                  <small>{new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short' }).format(new Date(v.criadaEm))} · {estado(v.status)}</small>
                </span>
                <span className="versao-seta">↗</span>
              </button>
            </li>
          ))}
        </ul>
      ) : <p className="versoes-vazio">Suas versões enviadas aparecerão aqui.</p>}
      <p className="historico-nota">Histórico desta sessão neste navegador.</p>
    </section>
  )
}
