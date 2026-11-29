# Assistente de Escrita Processual

Aplicação React/Vite com backend assíncrono em AWS SAM. A arquitetura e os pré-requisitos de implantação estão em [infra/README.md](infra/README.md).

## DevOps

- [Relatório de evolução e evidências](docs/relatorios/devops-evolucao.md)
- [Pipeline de CI e entrega](.github/workflows/ci.yml)
- [Prometheus e Grafana](monitoring/README.md)

Para executar localmente, use Node 22.22.2 ou superior em `frontend`, Python 3.12 para os testes do backend e as dependências de `infra/lambdas/requirements.txt`.
