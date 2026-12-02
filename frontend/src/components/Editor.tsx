type Props = {
  texto: string
  onTextoChange: (texto: string) => void
  consentimento: boolean
  onConsentimentoChange: (consentimento: boolean) => void
  ocupado: boolean
  onPublicar: () => void
}

export function Editor({ texto, onTextoChange, consentimento, onConsentimentoChange, ocupado, onPublicar }: Props) {
  const palavras = texto.trim() ? texto.trim().split(/\s+/).length : 0

  return (
    <section id="editor" className="painel editor">
      <div className="painel-cabecalho">
        <div>
          <div className="numero-secao">01 / ESCREVER</div>
          <h2>Suas ideias, no papel</h2>
          <p>Comece por onde quiser. O importante é dar o primeiro passo.</p>
        </div>
        <span className="icone-editor" aria-hidden="true">✎</span>
      </div>
      <div className="editor-corpo">
        <label htmlFor="texto" className="rotulo-editor">SUA REDAÇÃO <span>ESPAÇO LIVRE</span></label>
        <textarea
          id="texto"
          value={texto}
          onChange={e => onTextoChange(e.target.value)}
          placeholder={'Toda boa história começa com uma ideia.\n\nO que você quer dizer?'}
        />
        <div className="editor-rodape">
          <span>{palavras} {palavras === 1 ? 'palavra' : 'palavras'}</span>
          <span>Seu texto, sua voz ✳</span>
        </div>
      </div>
      <div className="publicar">
        <label className="consentimento">
          <input type="checkbox" checked={consentimento} onChange={e => onConsentimentoChange(e.target.checked)}/>
          <span>Li o <a href="/termo-de-ciencia" target="_blank" rel="noreferrer">termo de ciência</a> e autorizo o processamento desta revisão.</span>
        </label>
        <button className="botao-principal" disabled={!texto.trim() || !consentimento || ocupado} onClick={onPublicar}>
          {ocupado ? 'Enviando…' : 'Enviar para revisão'} <span>↗</span>
        </button>
      </div>
      <div className="aviso-editor">Ao enviar, uma nova versão é registrada. O rascunho fica apenas nesta página até você fechá-la.</div>
    </section>
  )
}
