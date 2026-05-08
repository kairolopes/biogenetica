# Bloqueio real de publicação

Tentei concluir a publicação final em `www.nexisx.com.br/biogenetica`, mas o ambiente atual impõe estes bloqueios reais:

1. **Este runtime está dentro de um container Docker**, não no host web público.
2. **O IP público visto daqui é `2.24.194.203`**, enquanto os domínios resolvem para:
   - `www.nexisx.com.br` -> `145.223.124.200`
   - `nexisx.com.br` -> `147.79.79.159`
3. **Não há Nginx neste ambiente**.
4. **Não há systemd funcional neste runtime** (`systemctl` não opera porque o container não é PID 1).
5. Há vestígios de `/etc/apache2`, mas não há stack Apache operacional aqui para eu recarregar/publicar do lado de fora.

## O que já ficou pronto

- app funcional em `http://127.0.0.1:8000/biogenetica`
- scripts de start/stop/status
- export HTML/MD/JSON
- consultas externas reais iniciais
- arquivo de reverse proxy Apache: `deploy/apache-biogenetica.conf`

## Próximo passo mínimo para publicação real

Executar no **host web que atende `www.nexisx.com.br`**:

1. subir o app neste host (ou apontar o proxy para o container correto)
2. habilitar módulos Apache: `proxy`, `proxy_http`, `headers`, `rewrite`
3. incluir `deploy/apache-biogenetica.conf` no VirtualHost do domínio
4. recarregar Apache

Sem acesso ao host que realmente atende o domínio, eu não consigo concluir a publicação externa daqui dentro.
