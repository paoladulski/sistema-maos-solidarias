# Deploy e monitoramento

## 1. Visão geral

A aplicação é publicada no **Render**, um serviço de nuvem que hospeda o sistema e o banco PostgreSQL. A configuração fica versionada no repositório:

| Arquivo | Função |
| --- | --- |
| `render.yaml` | Blueprint: cria o serviço web e o banco PostgreSQL de uma vez |
| `build.sh` | Instala dependências, coleta arquivos estáticos, aplica migrações e cria os dados de demonstração na primeira vez |
| `config/settings.py` | Lê as configurações de produção das variáveis de ambiente |

Fluxo de publicação:

```
push na main ──► GitHub Actions roda os testes
            └──► Render faz o build (build.sh) ──► verifica /saude/ ──► nova versão no ar
```

O Render só troca a versão no ar depois que o endereço `/saude/` da nova versão responde com sucesso. Se o build ou a verificação falharem, a versão anterior continua funcionando.

## 2. Como publicar (primeira vez)

1. Criar uma conta gratuita em https://render.com, entrando com a conta do GitHub.
2. No painel do Render, escolher **New → Blueprint** e selecionar o repositório `sistema-maos-solidarias`.
3. O Render lê o `render.yaml` e mostra o que vai criar: o serviço `maos-solidarias` e o banco `maos-solidarias-db`.
4. Preencher a variável **`DEMO_SENHA`**, que é a senha do usuário de demonstração `voluntario`. Escolha uma senha forte.
5. Confirmar com **Apply**. O primeiro deploy leva alguns minutos.
6. O endereço público aparece no topo da página do serviço, no formato `https://maos-solidarias-xxxx.onrender.com`.

Depois disso, cada push na `main` publica uma nova versão automaticamente.

### Variáveis de ambiente em produção

| Variável | Origem |
| --- | --- |
| `DJANGO_DEBUG=0` | fixa no `render.yaml` |
| `DJANGO_SECRET_KEY` | gerada automaticamente pelo Render |
| `DATABASE_URL` | ligada ao banco `maos-solidarias-db` |
| `DEMO_SENHA` | informada no painel, não fica no repositório |
| `RENDER_EXTERNAL_HOSTNAME` | fornecida pelo Render e usada para liberar o domínio |

### Limitações do plano gratuito

- O serviço web "dorme" após 15 minutos sem acessos, e o primeiro acesso depois disso demora cerca de 1 minuto. O monitor externo descrito abaixo faz acessos a cada 5 minutos, o que também mantém o serviço acordado.
- O banco PostgreSQL gratuito do Render **expira 30 dias após a criação**. Para uso real pela associação, é preciso migrar para um plano pago ou para outro provedor de PostgreSQL. Basta trocar a variável `DATABASE_URL`.

## 3. Monitoramento

O monitoramento tem quatro camadas, que se complementam.

### 3.1 Endpoint de saúde: `/saude/`

É um endereço público, sem login, que testa a aplicação e a conexão com o banco de dados:

```json
{"status": "ok", "banco": "ok", "versao": "c1a5ec2", "horario": "2026-12-07T19:20:31+00:00"}
```

- Responde **HTTP 200** quando está tudo funcionando.
- Responde **HTTP 503**, com `"banco": "indisponivel"`, quando o banco não responde, e registra o erro no log.
- O campo `versao` mostra qual commit está no ar.
- Não expõe nenhum dado pessoal das famílias.

### 3.2 Verificação de saúde do Render

O `render.yaml` define `healthCheckPath: /saude/`. O Render consulta esse endereço continuamente:

- se ele falhar repetidamente, o Render reinicia a aplicação e registra o evento;
- num deploy, a nova versão só entra no ar se `/saude/` responder com sucesso.

### 3.3 Monitor externo de disponibilidade: UptimeRobot

Detecta quedas (downtime) vistas de fora, como um usuário veria, e avisa por e-mail.

1. Criar uma conta gratuita em https://uptimerobot.com.
2. **Add New Monitor**, com o tipo **HTTP(s)**:
   - Friendly name: `Mãos Solidárias`
   - URL: `https://<endereço-do-render>/saude/`
   - Monitoring interval: **5 minutos**
3. Em **Alert contacts**, marcar o e-mail da responsável.
4. Opcional: o tipo **Keyword**, com a palavra `"ok"`, também alerta se a página responder sem o banco.

Resultado: em até 5 minutos após uma queda, chega um e-mail de alerta, e outro quando o sistema volta. O painel do UptimeRobot guarda o histórico de disponibilidade (uptime %) e o tempo de resposta.

### 3.4 Monitor agendado no GitHub Actions

O workflow `.github/workflows/monitoramento.yml` roda **a cada 15 minutos** no próprio repositório e também pode ser disparado manualmente, pelo botão **Run workflow** na aba **Actions**. Ele:

1. acessa `/saude/`, com até 4 tentativas para dar tempo de o plano gratuito "acordar", e exige HTTP 200 com `"status": "ok"`;
2. **se o sistema estiver fora do ar (DOWN):**
   - abre a issue **"🔴 Sistema fora do ar (monitoramento automático)"**, com o horário, o código HTTP e a resposta recebida;
   - se a issue já estiver aberta, acrescenta um comentário;
   - marca a execução como falha (❌), e o GitHub envia um e-mail de aviso;
3. **quando o sistema volta (UP):** comenta na issue e a fecha automaticamente.

Assim, a aba **Actions** guarda o histórico de cada verificação (✅ ou ❌), e as **Issues** funcionam como registro de incidentes, com início e fim de cada queda.

O agendamento usa os minutos 7, 22, 37 e 52 de cada hora, porque os minutos "redondos" (0, 15, 30 e 45) ficam sobrecarregados no GitHub. Mesmo assim, as execuções agendadas podem atrasar ou ser puladas em horários de pico. Além disso, o GitHub pausa workflows agendados depois de 60 dias sem commits no repositório. Por isso, ele complementa o UptimeRobot em vez de substituí-lo.

### 3.5 Registros (logs)

Os logs da aplicação vão para a saída padrão e aparecem na aba **Logs** do serviço no Render. Isso inclui cada requisição (formato do gunicorn), os erros da aplicação e as falhas da verificação de saúde.

## 4. Como verificar se está tudo funcionando

1. Abrir `https://<endereço-do-render>/saude/` e ver `"status": "ok"`.
2. Abrir o endereço principal e entrar com o usuário `voluntario` e a `DEMO_SENHA` definida.
3. No UptimeRobot, o monitor deve aparecer como **Up**, em verde.
4. Na aba **Actions** do GitHub, as execuções de "Monitoramento de disponibilidade" devem aparecer com ✅.
