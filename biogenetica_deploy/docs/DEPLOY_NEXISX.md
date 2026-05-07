# Deploy em www.nexisx.com.br/biogenetica

## Objetivo

Publicar a aplicação atrás do site principal existente, usando o caminho:

- `https://www.nexisx.com.br/biogenetica`

## Comportamento já preparado no app

A aplicação já suporta base path ` /biogenetica `.

Por padrão, o servidor sobe preparado para esse caminho.

## Exemplo de reverse proxy Nginx

```nginx
location /biogenetica/ {
    proxy_pass http://127.0.0.1:8000/biogenetica/;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}

location = /biogenetica {
    return 301 /biogenetica/;
}
```

## Observações

- o site raiz pode continuar servido normalmente em `/`
- a aplicação fica isolada em `/biogenetica`
- exports HTML/MD/JSON também saem com esse prefixo
- para produção real, adicionar SSL, backup, monitoração e headers de segurança

## Teste rápido

- abrir `https://www.nexisx.com.br/biogenetica`
- enviar um VCF/TSV
- verificar criação do caso
- abrir exportação HTML
- usar "Salvar em PDF / Imprimir"
```