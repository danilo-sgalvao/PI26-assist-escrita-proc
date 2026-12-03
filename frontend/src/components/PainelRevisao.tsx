import type { Revisao } from '../api/revisoes'
import { estado } from './versoes'

type Props = { ativa?: Revisao; onAtualizar: (id: string) => void }

export function PainelRevisao({ ativa, onAtualizar }: Props) {
  return (
    <section className="painel revisao">
      <div className="painel-cabecalho">
        <div>
          <div className="numero-secao">02 / REFLETIR</div>
          <h2>Sua revisão</h2>
          <p>Um olhar para seguir em frente.</p>
        </div>
        <span className="icone-revisao">✳</span>
      </div>
      <div className="revisao-conteudo" aria-live="polite">
        {!ativa ? (
          <div className="estado-vazio">
            <div className="estado-icone">✳</div>
            <h3>O próximo passo começa aqui</h3>
            <p>Envie uma versão para receber orientações sobre sua escrita.</p>
          </div>
        ) : (
          <>
            <div className="status-revisao">
              <span className="ponto"/>
              <span>{estado(ativa.status)}</span>
              <button className="botao-texto" onClick={() => onAtualizar(ativa.id_producao)}>Atualizar ↻</button>
            </div>
            {ativa.status === 'CONCLUIDO' ? (
              ativa.sugestoes?.length ? (
                <ul className="sugestoes">
                  {ativa.sugestoes.map((s, i) => <li key={i}><span>0{i + 1}</span><p>{s}</p></li>)}
                </ul>
              ) : <p className="texto-apoio">A revisão está pronta. As orientações aparecerão aqui quando estiverem disponíveis.</p>
            ) : (
              <p className="texto-apoio">
                {ativa.status === 'ERRO' ? 'Tente atualizar novamente ou procure seu professor.' : 'Estamos preparando suas orientações. Você pode continuar escrevendo enquanto isso.'}
              </p>
            )}
          </>
        )}
      </div>
      <div className="revisao-rodape"><span>✦</span> Orientações para apoiar, não substituir.</div>
    </section>
  )
}
