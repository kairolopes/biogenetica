# Deploy grátis recomendado: Render

Escolha feita: **Render**.

Motivo: é o caminho grátis mais simples para esta app Python com domínio customizado e sem depender do painel Docker da Hostinger.

## O que já ficou pronto no código

- suporte a `PORT` dinâmico para PaaS
- suporte a `BASE_PATH=/` para rodar direto no domínio
- `Dockerfile` pronto
- `render.yaml` pronto

## Como publicar no Render

1. criar conta grátis no Render
2. criar ou conectar um repositório Git com este projeto
3. no Render, escolher **New + Blueprint** ou importar o repositório
4. apontar para o arquivo `render.yaml`
5. aguardar o deploy
6. no serviço criado, adicionar custom domain:
   - `bio.nexisx.com.br`
7. no DNS da Hostinger, manter:
   - `A bio -> 2.24.194.203` **somente se quiser continuar no VPS**
   - **ou** trocar o destino conforme o Render pedir nos custom domains

## Observação importante

Render grátis faz spin-down após inatividade. Para demo/teste isso costuma ser aceitável.

## Saúde do app

- health check: `/health`

## Start

O deploy usa o `Dockerfile`, então não precisa inventar comando manual.
