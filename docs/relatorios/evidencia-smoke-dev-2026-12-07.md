# Evidência do smoke test de leitura — dev

Data: 07/12/2026. Ambiente: `https://damx17z8e3kib.cloudfront.net`; API pública configurada no frontend. Testes executados sem criar, editar ou excluir dados. As senhas e os tokens não foram gravados neste arquivo.

| Verificação | Resultado |
|---|---|
| `GET /` no site CloudFront | HTTP 200 |
| `GET /saude` na API | HTTP 200 |
| `GET /eu` sem token | HTTP 401 |
| Login do professor de teste | Sucesso, sem desafio de troca de senha |
| Professor: `GET /eu` | HTTP 200 |
| Professor: `GET /turmas` | HTTP 200; 4 itens |
| Professor: `GET /atividades` | HTTP 200; 4 itens |
| Login do estudante de teste | Sucesso, sem desafio de troca de senha |
| Estudante: `GET /eu` | HTTP 200 |
| Estudante: `GET /turmas` | HTTP 403 |
| Estudante: `GET /atividades` | HTTP 200; 4 itens |

A resposta 403 do estudante em `/turmas` é compatível com a restrição por perfil informada pelo grupo. O teste não cobre criação de turmas, escrita, apoio, submissão, WebSocket nem uso do navegador. O smoke test de homologação da `v2.0.0` (7/7) foi executado pela pipeline e está documentado no registro de implantação.
