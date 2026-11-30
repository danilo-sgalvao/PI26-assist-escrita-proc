# Release e rollback

| Campo | Valor |
|---|---|
| Versão | 0.1 |
| Data | 30/11/2026 |
| Autor | Luiz Augusto Godinho (com apoio de IA) |
| Revisor | Pendente |
| Estado | Proposta. **O rollback ainda não foi ensaiado na conta AWS** |
| Tarefa | T109 (#115) |

## 1. Release

1. Passe as linhas de "Não lançado" do `CHANGELOG.md` para uma seção com a versão e a data, num PR.
2. Depois do merge, crie a tag no commit da `main`. Uma tag publicada não é movida nem apagada: erro se corrige com outra versão.
3. Confira o deploy e o smoke test antes de anunciar a versão.

O nome das tags por marco ainda depende de decisão da equipe (#115).

## 2. Antes de cada deploy

- Anote a tag no ar e a versão de cada alias (comando da seção 3).
- Se houver migração, faça um snapshot do banco (seção 5).
- Revise o change set: nenhum bucket, tabela, pool do Cognito ou banco com substituição.

## 3. Voltar as Lambdas

Cada Lambda tem o alias `vivo`, que a API, a fila e o WebSocket chamam. Durante o deploy, o CodeDeploy volta o alias sozinho se o alarme de erro da função disparar. O autorizador não tem esse alarme, porque todo token vencido conta como erro dele: confira o login depois do deploy.

Para voltar à mão, sem novo deploy:

```powershell
$funcao = aws cloudformation describe-stack-resource --stack-name <stack> --logical-resource-id Processador --query "StackResourceDetail.PhysicalResourceId" --output text
aws lambda get-alias --function-name $funcao --name vivo --query FunctionVersion
aws lambda list-versions-by-function --function-name $funcao --query "Versions[].[Version,LastModified]" --output text
aws lambda update-alias --function-name $funcao --name vivo --function-version <versao-anterior>
```

- **Só para estancar:** a mudança à mão diverge do CloudFormation. Em seguida, reimplante o commit da tag anterior, para que a stack volte a descrever o que está no ar.
- **Mesmo código:** `Ingestao`, `Consulta`, `Conexao`, `Autorizador` e `Processador` mudam juntas. Se o defeito envolver o contrato entre elas, volte todas.
- **O que não volta:** o template (rotas, permissões, filas), os textos do S3, as sugestões do DynamoDB e as linhas do PostgreSQL.

## 4. Voltar o frontend

Gere o build a partir da tag anterior e publique de novo, na ordem do `infra/README.md` (o `index.html` por último). Como a publicação não apaga os arquivos antigos de `assets/`, o `index.html` anterior continua encontrando os seus. No fim, invalide o CloudFront.

## 5. Voltar o banco

- **Antes da migração:** `aws rds create-db-snapshot --db-instance-identifier entrelinhas-base-postgres --db-snapshot-identifier antes-<migracao>`.
- **Preferência:** corrigir com uma migração nova. Restaurar um snapshot perde tudo o que foi gravado depois dele e cria **outra** instância, com endereço novo, o que exige reimplantar com outro `DatabaseHost`.
- **RN04:** o rollback nunca apaga versões do aluno. Por isso, a migração precisa ser compatível com o código anterior: primeiro adiciona, e só numa versão seguinte remove.
- A ferramenta de migração e o teste de restauração são da T73 (#79).

## 6. Implantação gradual

O parâmetro `TipoImplantacao` escolhe como o tráfego muda: `AllAtOnce` (padrão), `Canary10Percent5Minutes` ou `Linear10PercentEvery1Minute`. Com o volume da POC, 10% do tráfego pode ser nenhuma chamada em 5 minutos, e o canário não prova nada. Por isso, o padrão é trocar tudo de uma vez, e o smoke test faz a verificação.

## 7. Ensaio de rollback

A preencher na conta AWS. A T109 só fecha com as três linhas.

| Alvo | Data | De → para | Passos | Tempo | Resultado |
|---|---|---|---|---|---|
| Lambdas | | | | | |
| Frontend | | | | | |
| Banco (com a T73) | | | | | |

## 8. Uso de IA

Redigido com apoio do Claude Code (Claude Opus 5.5) a partir do template e do registro de implantação. Os comandos não foram executados na conta.
