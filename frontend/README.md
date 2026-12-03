# Frontend Entrelinhas

Interface React + TypeScript para o processo de escrita. A tela principal usa as rotas de atividades, produções, versões, etapas, apoios e submissão documentadas em `../docs/arquitetura/modelo-de-dados-e-api.md`. O incremento e os passos de implantação estão em `../docs/manutencao/processo-escrita-completo.md`.

## Executar

Requisitos: Node.js 22.22.2 ou superior. Copie `.env.example` para `.env.local` e preencha `VITE_API_URL` (com `/v1`), `VITE_COGNITO_REGION` e `VITE_COGNITO_CLIENT_ID` com as saídas da stack. `VITE_WEBSOCKET_URL` permite atualização imediata do apoio. Sem WebSocket, o cliente consulta pedidos pendentes a cada dez segundos.

```sh
npm ci
npm run dev
npm run lint
npm test
npm run build
```

As variáveis `VITE_*` são públicas no bundle. Não inclua segredos. O `index.html` deve ser publicado por último, com `no-cache`; os assets com hash recebem cache imutável, conforme `infra/README.md`.

## Fluxo

O professor cria uma turma, confirma o consentimento do responsável ao matricular o estudante, cria a atividade e acompanha o processo. O estudante aceita o termo de ciência, inicia a produção, trabalha nas quatro etapas, marca versões, pede apoio, compara e submete. O salvamento automático ocorre a cada minuto enquanto há alterações. As versões e orientações são carregadas do servidor ao reabrir uma atividade.

O primeiro acesso aceita `NEW_PASSWORD_REQUIRED`. Outras etapas de autenticação Cognito ainda exigem suporte adicional. Sem conexão, o texto que ainda não foi salvo permanece apenas na memória da página; confirme o horário do último salvamento antes de fechá-la.

## Espaço do professor

O perfil de professor vem do grupo Cognito `professores` no pool do ambiente. Um administrador autorizado cria o acesso e adiciona a pessoa a esse grupo; apenas ter um e-mail de professor não concede o perfil. Ao entrar, o professor pode criar e selecionar turmas, vincular estudantes com consentimento do responsável, publicar atividades e acompanhar cada produção. O acompanhamento mostra a etapa, o texto atual, indicadores e as versões salvas. O estudante precisa entrar com o mesmo e-mail usado na matrícula para receber as atividades.

Para validar em ambiente real, aplique a migração `002_escrita_processual.sql` antes de publicar o backend e o frontend desta versão. O CloudFront publicado em 27/11/2026 ainda serve a interface anterior e não demonstra este fluxo.
