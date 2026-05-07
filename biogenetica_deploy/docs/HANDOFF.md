# Handoff final — Sara Exoma Platform

## URL pretendida

- `https://www.nexisx.com.br/biogenetica`

## Estado atual

A aplicação já está funcional localmente e preparada para ficar atrás do site principal em `/biogenetica`.

## Abrir localmente

- `./start_sara.sh`
- ou abrir direto: `http://127.0.0.1:8000/biogenetica`

## Operação persistente

Para deixar subindo sozinha no boot:

- `./install_service.sh`

Para remover:

- `./uninstall_service.sh`

## Reverse proxy

Usar a configuração de `docs/DEPLOY_NEXISX.md` no Nginx do domínio principal.

## Fluxo para demo

1. abrir a plataforma
2. enviar `examples/example.vcf`
3. conferir relatório
4. abrir histórico de casos
5. abrir export HTML
6. salvar em PDF no navegador

## Arquivos-chave

- `app/server.py`
- `app/analyzer.py`
- `app/external_sources.py`
- `app/storage.py`
- `app/report_html.py`
- `deploy/sara-biogenetica.service`
- `docs/DEPLOY_NEXISX.md`

## Limitação importante

A plataforma já enriquece resultados com consultas externas reais, mas ainda não cobre todas as bases do escopo original e não substitui validação clínica/regulatória.
