# Deploy contínuo

| Campo | Valor |
|---|---|
| Versão | 0.1 |
| Data | 30/11/2026 |
| Autor | Luiz Augusto Godinho (com apoio de IA) |
| Revisor | Pendente |
| Estado | Proposta. **Nunca executado na conta AWS** |
| Tarefa | T105 (#111) |

## 1. Como funciona

Uma tag `vX.Y.Z` na `main` (ou o disparo manual com uma tag existente) roda o `.github/workflows/deploy.yml`:

1. confere o padrão da tag e se o commit está na `main`;
2. espera a aprovação do ambiente `hml`, se configurada;
3. roda os testes e assume o papel da AWS por OIDC, sem chave guardada;
4. implanta o backend (`implantar.sh`), que recusa substituir ou remover recurso com dados;
5. publica o site (`publicar-site.sh`);
6. roda o smoke test (`teste_fumaca.py`).

Sem tag nada acontece: o workflow não roda em PR nem em push na `main`, e não deixa a `main` vermelha por falta de configuração.

## 2. Preparação (uma vez, por quem administra)

1. **AWS:** revise e crie a stack dos papéis. Se a conta já tiver o provedor OIDC do GitHub, informe `ProvedorExistente`.

   ```powershell
   aws cloudformation deploy --stack-name entrelinhas-entrega --template-file infra/entrega-github.yaml --capabilities CAPABILITY_IAM --region us-east-2
   ```

   O papel só aceita o `sub` do token que começa por `PrefixoSujeito`. O repositório usa o **sujeito imutável** do GitHub, com os IDs do dono e do repositório (`repo:dono@id/repo@id`), e não só os nomes. Confira o valor com `gh api repos/{dono}/{repo}/actions/oidc/customization/sub` (campo `sub_claim_prefix`). Com o prefixo errado, o passo de credenciais falha com `Not authorized to perform sts:AssumeRoleWithWebIdentity` (03/12/2026, primeiro deploy da `v2.0.0`).

2. **GitHub, ambiente `hml`:** crie em *Settings > Environments*, com **revisor obrigatório** e *deployment* limitado a tags `v*`. Crie antes da primeira tag: um ambiente inexistente é criado sozinho e sem proteção.
3. **Variáveis do ambiente:** `AWS_PAPEL_ENTREGA` e `AWS_PAPEL_EXECUCAO`, com as saídas da stack.
4. **Regra de tags:** bloqueie mover e apagar tags `v*` (*Settings > Rules*).
5. **Primeiro deploy à mão:** rode uma vez `implantar.sh hml` com o administrador e `PAPEL_EXECUCAO`, para criar a `aws-sam-cli-managed-default`, que o papel do GitHub não pode criar.

## 3. Antes de cada deploy

- **Ligue o NAT e o banco** (`infra/README.md`). Sem eles, o deploy passa, mas o smoke test falha.
- **Aplique as migrações** no banco de `hml` pelo CloudShell: `bash infra/scripts/preparar-banco.sh entrelinhas-base entrelinhas_hml`. Na primeira vez, o script cria o banco. O workflow não aplica as migrações, porque o banco é privado (T73, #79).
- Ao terminar, **desligue o NAT e o banco** e registre a sessão no `infra/registro-implantacao.md`.

## 4. O que o smoke test confere

`/saude`, recusa sem token (POST e GET), POST com 202, `404` para outro aluno antes e depois do resultado, e de 1 a 3 orientações em até 2 minutos. Usa dois usuários sintéticos `@example.com`, com senha aleatória, apagados no fim. **Não confere** o aviso pelo WebSocket nem o site no navegador.

Se o smoke test falhar, a versão **já está no ar**: siga o guia de release e rollback (T109) ou dispare o workflow com a tag anterior.

## 5. Segurança: pontos para a revisão

- **Quem pode implantar:** só um job do ambiente `hml` assume o papel. A proteção do ambiente é, portanto, a barreira principal. Quem tem escrita no repositório pode criar tag e mudar o workflow num commit fora da `main`; a conferência da tag fica no próprio workflow e não segura esse caso. O revisor obrigatório segura.
- **Papel de execução:** é amplo, porque o CloudFormation cria Lambdas, papéis e APIs. Como pode criar papéis com política própria (nome `entrelinhas-hml-*`) e passá-los a uma Lambda, quem controla o template controla a conta. Um *permissions boundary* fecharia essa brecha e fica como melhoria.
- **`Deny`:** impede apagar textos, tabela e contas pelo papel de execução. Não impede o caso acima.
  - **Efeito colateral:** se a **criação** da stack falhar, o rollback não consegue apagar o Cognito, e a stack fica em `ROLLBACK_FAILED`. Os buckets e as tabelas ficam para trás (`Retain`). Para tentar de novo, um administrador confere se estão vazios, apaga o Cognito, apaga a stack e depois os buckets e as tabelas. O bucket das redações precisa sumir, porque tem nome fixo e a nova criação falharia. Foi o que aconteceu no primeiro deploy da `v2.0.0`, em 03/12/2026.
- **Políticas gerenciadas:** o papel de execução só anexa as políticas da lista do `iam:AttachRolePolicy`. Se o template passar a usar outra (o SAM acrescenta algumas sozinho, como a `AWSLambdaSQSQueueExecutionRole` do evento SQS), inclua-a na lista e atualize a `entrelinhas-entrega` antes do deploy.
- **Actions:** estão fixadas por versão, e não por SHA, como na CI.

## 6. Relação com o PR #141

O #141 foi reduzido à refatoração do processador e não publica mais a SPA. Este fluxo é o único que implanta, e publica backend e site juntos, por tag, como pede a T105.

## 7. Uso de IA

Redigido com apoio do Claude Code (Claude Opus 5.5). Os scripts foram testados com dublês da AWS, e os templates, com o cfn-lint. Nada foi executado na conta.
