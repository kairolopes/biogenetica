# Sara Exoma Platform

Aplicação conversacional para análise técnica preliminar de arquivos `.vcf` e `.tsv` com foco em exoma/NGS.

Caminhos de publicação preparados:

- `https://www.nexisx.com.br/biogenetica` (rota no VPS/Hostinger)
- `https://bio.nexisx.com.br` (subdomínio dedicado, mais simples)
- deploy grátis alternativo via Render

## O que esta versão já entrega

- interface web conversacional com aparência comercial
- suporte de publicação em **`/biogenetica`**
- upload de arquivo VCF/TSV pelo navegador
- detecção de tipo de arquivo
- leitura estrutural do arquivo
- estatísticas descritivas
- avaliação preliminar de métricas técnicas disponíveis
- priorização preliminar de variantes
- relatório técnico estruturado em português
- histórico de casos salvos
- exportação de relatório em `.md`, `.json` e `.html`
- exportação HTML pronta para **Salvar em PDF / Imprimir**
- consultas externas reais integradas a fontes públicas viáveis nesta versão:
  - **ClinVar / NCBI E-utilities**
  - **PubMed / NCBI E-utilities**
  - **Ensembl REST**
- aproveitamento de frequência populacional quando recuperável via Ensembl (incluindo populações `gnomAD` expostas por esse endpoint)
- inicialização simplificada por script/atalho
- opção de execução persistente via **systemd**
- configuração pronta para deploy grátis via **Render**

## Como abrir sem digitar código do app

### Opção 1 — um clique

Use o arquivo:

- `Sara Exoma Platform.desktop`

ou execute o script:

- `start_sara.sh`

Isso sobe o servidor local e tenta abrir o navegador automaticamente em:

- `http://127.0.0.1:8000/biogenetica`

### Opção 2 — execução manual

```bash
python3 app/server.py
```

Depois abra:

- <http://127.0.0.1:8000/biogenetica>

## Operação persistente

Para deixar a plataforma iniciando sozinha no boot do servidor:

```bash
./install_service.sh
```

Para remover o serviço:

```bash
./uninstall_service.sh
```

## Como parar

- `stop_sara.sh`

## Como verificar status

- `status_sara.sh`

## Recursos da interface

- criar e salvar casos
- usar código interno do caso
- registrar identificação do paciente
- preencher fenótipo e contexto técnico
- abrir análises antigas no painel lateral
- baixar relatório em Markdown
- baixar estrutura completa em JSON
- abrir exportação HTML com identidade visual e salvar em PDF pelo navegador

## Estrutura principal

- `app/server.py` — servidor HTTP local e API com suporte a `/biogenetica`
- `app/analyzer.py` — parsing, estatísticas, priorização e geração do relatório
- `app/external_sources.py` — consultas externas reais a ClinVar, PubMed e Ensembl
- `app/storage.py` — persistência local em SQLite + exportações
- `app/report_html.py` — exportação HTML com identidade visual NexisX
- `deploy/sara-biogenetica.service` — unit file para execução persistente
- `app/static/index.html` — interface comercial web
- `app/static/app.js` — fluxo conversacional e painel de casos
- `tests/test_analyzer.py` — testes básicos do motor analítico
- `docs/DEPLOY_NEXISX.md` — guia de publicação em `www.nexisx.com.br/biogenetica`
- `docs/HANDOFF.md` — resumo final de entrega
- `render.yaml` — blueprint pronto para Render
- `Dockerfile` — imagem pronta para PaaS/Docker
- `docs/FREE_DEPLOY_RENDER.md` — caminho grátis alternativo

## API principal

### `POST /biogenetica/api/analyze`

Payload JSON:

```json
{
  "filename": "sample.vcf",
  "content": "...conteúdo do arquivo...",
  "context": {
    "case_code": "KA-EXOMA-001",
    "patient_label": "Paciente A",
    "phenotype": "...",
    "clinical_hypothesis": "...",
    "sample_type": "...",
    "sequencing_type": "WES",
    "reference_genome": "GRCh38"
  }
}
```

### `GET /biogenetica/api/cases`
Lista casos salvos.

### `GET /biogenetica/api/cases/<id>`
Abre um caso salvo.

### `GET /biogenetica/exports/<arquivo>`
Baixa ou abre relatório exportado.

## Limites desta versão

- ainda não consulta todas as bases citadas no prompt original
- OMIM, COSMIC, CIViC, OncoKB, Franklin, VarSome e HGMD não foram integradas nesta rodada
- classificação ACMG/AMP ainda é **preliminar e assistida**, não uma curadoria clínica formal completa
- não substitui pipeline bioinformático validado
- ainda não possui autenticação, multiusuário, criptografia, trilha formal de auditoria e integrações regulatórias

## Leitura direta

Ela já está **forte para demo e teste com cliente**, inclusive com consultas externas reais, relatório exportável com cara de produto e operação local mais estável.

Ela **ainda não está pronta para venda clínica definitiva** sem a camada de conformidade, validação e integrações especializadas restantes.
