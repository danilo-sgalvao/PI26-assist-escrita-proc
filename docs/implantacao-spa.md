# Entrega da SPA (T105, #111)

**Estado:** workflow preparado; execução em AWS pendente. As stacks foram desligadas em 29/11/2026, conforme a revisão do PR #141. Não há evidência de publicação ou URL pública validada.

O workflow [deploy.yml](../.github/workflows/deploy.yml) aceita uma tag `vX.Y.Z` integrada à `main` ou uma execução manual a partir da `main`. A numeração das próximas tags deve ser decidida pelo grupo na T109 (#115), considerando a Tabela 90 do plano. Criar uma tag não faz parte deste PR.

## Preparação

Confirme a Região em **AWS Settings > View all projects > Overview > Additional Info > Region**. O projeto usa `us-east-2`; o workflow fixa essa Região para SAM, Cognito e credenciais AWS. Reative e valide a stack antes da primeira execução. Confira também o plano pago e os gastos em **AWS Settings > Billing**.

Configure como variáveis do **repositório**: `VITE_API_URL` (saída `UrlRest`, já com `/v1`), `VITE_WEBSOCKET_URL` (saída `UrlWebSocket`) e `VITE_COGNITO_CLIENT_ID`. Configure no ambiente **production**: `AWS_ROLE_ARN`, `FRONTEND_BUCKET` e `CLOUDFRONT_DISTRIBUTION_ID`. O papel OIDC deve exigir `aud=sts.amazonaws.com` e um `sub` específico deste repositório e do ambiente `production`, com permissões limitadas ao bucket da SPA e à invalidação da distribuição. Restrinja as branches e tags autorizadas nas regras do ambiente `production` no GitHub. A exigência de aprovador no ambiente também é configurada no GitHub, não pelo YAML.

## Ordem dos jobs

1. **Preflight:** confirma tag SemVer ou execução manual na `main` e exige que o commit esteja integrado à `main`.
2. **Frontend, Python e infra:** executam lint, análise estática, testes e build. O frontend confirma as variáveis antes de gerar o artefato `frontend-dist`; o SAM valida o template em `us-east-2`.
3. **Deploy:** após os três jobs verdes e eventual aprovação do ambiente, obtém credenciais temporárias via OIDC. Publica JS e CSS versionados com cache imutável, depois o favicon, depois `index.html` com `no-cache`. Só então invalida o CloudFront.

O grupo de concurrency `spa-production` serializa as publicações e não cancela uma execução em andamento. Não há `--delete`: índices ainda em cache podem precisar de assets antigos. Isso aumenta o armazenamento S3 ao longo do tempo; a equipe deve definir uma limpeza controlada após a janela de cache e de rollback. Invalidações do CloudFront também podem gerar custo. Para reverter a SPA, publique novamente o artefato de uma tag anterior integrada à `main`; os assets antigos permanecem no bucket.

O método é **entrega contínua**: testes são automáticos, mas a publicação exige tag ou acionamento manual, e pode exigir aprovação do ambiente. O backend SAM e migrações não são implantados por este workflow.
