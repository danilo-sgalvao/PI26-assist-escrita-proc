# Runbook de operação

| Campo | Valor |
|---|---|
| Versão | 0.2 |
| Data | 02/12/2026 (v0.1: 30/11/2026) |
| Autor | Luiz Augusto Godinho (com apoio de IA); v0.2 por Danilo Galvão, com os ajustes da revisão de Felipe Nunes |
| Revisor | Pendente |
| Estado | Proposta. **Os procedimentos não foram ensaiados na conta AWS** |
| Tarefa | T107 (#113), só a parte do documento. A rotina automática de reconciliação continua pendente |

Região `us-east-2`. Nos comandos, `<stack>` é a stack da aplicação. Os alarmes e os logs em JSON citados aqui são da T106 (#112).

## 1. Regras

- **Nunca** apague ou altere texto, versão ou linha de `revisoes` (RN04), nem para "limpar" um erro.
- **Nunca** copie texto de aluno, token ou senha para issue, log ou conversa. Use o `id_producao`.
- Uma pessoa conduz e outra confere. Anote a hora de cada passo.
- No fim, registre a sessão em `infra/registro-implantacao.md` e abra um DEF se a causa for defeito.

## 2. Severidade

As severidades e os prazos são os da seção 9.6 do plano v1.2 (Tabela 88). Os exemplos são *sugeridos*.

| Severidade | Exemplo na operação | Primeira ação |
|---|---|---|
| Bloqueante | Um aluno lê o texto de outro; texto perdido; credencial exposta | Tirar do ar ou revogar a credencial **antes** de investigar |
| Alta | Nenhum envio funciona; toda revisão cai na DLQ | Voltar a versão anterior, se houve deploy |
| Média | Revisões atrasadas; WebSocket fora (a consulta a cada 10 s cobre) | Seções 4 a 7 |
| Baixa | Mensagem confusa, painel sem dado | Abrir DEF |

## 3. Primeiro diagnóstico

1. **NAT e banco estão ligados?** É a causa mais comum.

   ```powershell
   aws cloudformation describe-stacks --stack-name entrelinhas-base --query "Stacks[0].Outputs[?OutputKey=='NatLigado'].OutputValue" --output text
   aws rds describe-db-instances --db-instance-identifier entrelinhas-base-postgres --query "DBInstances[0].DBInstanceStatus" --output text
   ```

2. **Houve deploy recente?** Se o problema começou nele, volte a versão antes de depurar.
3. **O que dizem os logs?** O que dá para filtrar depende de a T106 (#143) já estar integrada:
   - **Hoje, sem a T106:**
     - `ingestao` e `consulta` registram `Falha inesperada em <método> <rota>: <tipo> (sqlstate=<código>)` (DEF-003), sem `id_producao` nem texto. Procure por `Falha inesperada` nos grupos `/aws/lambda/<função>`;
     - o processador registra só `Falha no processamento de mensagem`, sem `id_producao` nem tipo da exceção. A mensagem que falhou se acha pela DLQ (seção 4), que traz a chave do objeto e, nela, o `id_producao`.
   - **Com a T106:** os logs passam a ser JSON com `id_producao` e nível, e dá para filtrar por `id_producao` ou por `level = "ERROR"`. Confira os campos no template antes de usar o filtro.

| Sintoma | Causa provável | Seção |
|---|---|---|
| `POST` e `GET` em 503 | Banco parado ou sem rede | 3 |
| `GET /saude` em 200 e o resto falhando | Normal: a rota é um *mock* e não mede o backend | 3 |
| `202`, mas a revisão não conclui | NAT desligado, Bedrock ou DLQ | 4 e 6 |
| Revisão em `PROCESSANDO` há muito tempo | Upload falhou ou mensagem na DLQ | 5 |
| Muitos `Unauthorized` no autorizador | Aba esquecida com token vencido (DEF-002, #137) | 7 |

## 4. Mensagens na DLQ

Uma mensagem chega à `FilaFalhas` depois de 5 tentativas e traz só a referência do objeto, e não o texto.

**Prazo para agir:** a retenção é de 14 dias, mas, em filas SQS padrão, o prazo conta desde a entrada da mensagem na **fila de origem**. Quando a mensagem vai para a DLQ, ela mantém a data original. O tempo que resta na DLQ é, portanto, 14 dias menos o tempo que ela passou nas tentativas. Trate a DLQ no mesmo dia em que o alarme ou a contagem acusar mensagens.

1. Conte as mensagens e descubra a causa pelos logs. **Não reprocesse antes de corrigir**: elas voltariam para a DLQ e gastariam chamadas ao modelo.

   ```powershell
   $dlq = aws cloudformation describe-stacks --stack-name <stack> --query "Stacks[0].Outputs[?OutputKey=='FilaFalhas'].OutputValue" --output text
   aws sqs get-queue-attributes --queue-url $dlq --attribute-names ApproximateNumberOfMessages QueueArn
   ```

2. Corrija a causa e devolva as mensagens à fila de origem:

   ```powershell
   aws sqs start-message-move-task --source-arn <ARN da FilaFalhas> --max-number-of-messages-per-second 1
   aws sqs list-message-move-tasks --source-arn <ARN da FilaFalhas>
   ```

3. Confira que a DLQ zerou e que as revisões concluíram. O reprocessamento é idempotente: o resultado já gravado não muda, e o aviso ao aluno pode se repetir.
4. **Não use `purge-queue`.** Se uma mensagem for inválida, registre o `id_producao` e deixe-a expirar.

## 5. Revisões presas em `PROCESSANDO`

S3 e PostgreSQL não formam transação. Por isso, uma linha pode ficar sem objeto no S3. Pelo CloudShell em VPC, com o usuário de migração, **só leitura**:

```sql
SELECT id, chave_s3 FROM revisoes WHERE status = 'PROCESSANDO';
```

Para cada linha, veja se há objeto e resultado:

```bash
aws s3api list-object-versions --bucket <BucketRedacoes> --prefix redacoes/<id>.txt --query "Versions[].VersionId"
aws dynamodb get-item --table-name <TabelaSugestoes> --key '{"id_producao":{"S":"<id>"}}' --projection-expression id_producao
```

| Objeto no S3 | Item no DynamoDB | O que houve | O que fazer |
|---|---|---|---|
| Não | Não | O upload falhou e o aluno recebeu 503 | Nada a recuperar. A linha fica (RN04), até a rotina da T107 ter um estado próprio para ela |
| Sim | Não | O evento se perdeu ou está na DLQ | Seção 4. Se não estiver na DLQ, reenvie o evento (abaixo) |
| Sim | Sim | Falhou depois de gravar o resultado | Reenvie o evento: o processador não chama o modelo de novo e só conclui |
| Não | Sim | Não deveria existir | Pare e trate como defeito de severidade alta |

Para reenviar, mande à `FilaRevisoes` a mesma forma do evento do S3, com a versão exata do objeto:

```bash
aws sqs send-message --queue-url <FilaRevisoes> --message-body '{"Records":[{"eventSource":"aws:s3","eventName":"ObjectCreated:Put","s3":{"bucket":{"name":"<BucketRedacoes>"},"object":{"key":"redacoes/<id>.txt","versionId":"<VersionId>"}}}]}'
```

Não regrave o objeto para gerar outro evento: isso criaria uma versão nova, e o processador recusaria a divergência.

## 6. Falha do Bedrock

| Sinal nos logs | Causa | Ação |
|---|---|---|
| `erro` de conexão ou tempo esgotado | NAT desligado | Ligar o NAT e, depois, a seção 4 |
| `ThrottlingException` (aparece como `ClientError`) | Cota | Esperar e reprocessar aos poucos |
| `ClientError` em toda chamada | Permissão ou modelo indisponível na região | Conferir `BedrockModelArn` e o acesso ao modelo |
| "Resposta do modelo fora do formato" | O modelo fugiu da ferramenta | Não é falha: o aluno recebeu a orientação de reserva (FA02). Se for frequente, levar à T94 |

Sem a T106, o log do processador não guarda nem o tipo do erro (seção 3). Com ela, guarda só o tipo. Para distinguir os casos de `ClientError`, veja o X-Ray ou as métricas do Bedrock. **Não troque de modelo na urgência** sem registrar: a escolha é do ADR-006 (#73). O aluno pode continuar escrevendo (RNF08).

## 7. Autorizador e WebSocket

O WebSocket é um atalho: sem ele, a página consulta a cada 10 s. Muitos `Unauthorized` em ritmo regular indicam o DEF-002: feche a aba ou recarregue a página. Um salto de origem desconhecida deve ser tratado como suspeita de abuso.

## 8. Encerramento da sessão

1. DLQ vazia e nenhuma revisão presa sem explicação.
2. **Só em ambiente de teste ou demonstração que possa ficar fora do ar:** NAT desligado e banco parado (`infra/README.md`). O RDS religa sozinho depois de 7 dias. **Num ambiente em uso, como o piloto com turma, não desligue nada.** Sem o NAT, as Lambdas perdem o acesso ao Bedrock e ao Cognito. Sem o banco, nenhuma rota funciona. Antes de desligar, confirme que nenhum ambiente que dependa da `entrelinhas-base` está em uso: `dev` e `hml` usam a mesma instância.
3. Registro da sessão escrito e DEF aberto, se for o caso.

## 9. Ensaios

A preencher na conta AWS.

| Procedimento | Data | Quem | Resultado |
|---|---|---|---|
| Reprocessar a DLQ | | | |
| Reenviar um evento | | | |
| Falha do Bedrock (NAT desligado) | | | |

## 10. Uso de IA

Redigido com apoio do Claude Code (Claude Opus 5.5), a partir do código, do template e do registro de implantação. Os comandos não foram executados.
