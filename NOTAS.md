# NOTAS — Instalação e ambiente de testes (MC851)

Registro de cada passo, problema encontrado e solução.

## Passo 1 — Preparar a máquina (Larissa, Linux / Ubuntu, kernel 5.15)

- Docker Engine 29.9.0 e plugin Docker Compose v5.6.0 instalados.
- Usuário adicionado ao grupo `docker` para rodar sem `sudo`.
  - **Problema:** o grupo novo só vale após novo login.
  - **Solução:** reiniciar a máquina (ou sair e entrar na sessão). Depois disso,
    `docker ps` e `docker run --rm hello-world` funcionaram sem `sudo`.
- Espaço livre em disco: ~758 GB (bem acima dos ~10 GB necessários).

## Passo 2 — Fork e clone

- Fork criado em https://github.com/l177126/elasnocongressobot (branch `master`).
- Clone por HTTPS em `~/elasnocongressobot`.
  - **Problema:** `ssh -T git@github.com` retornou `Permission denied (publickey)`:
    a chave SSH local não está cadastrada no GitHub.
  - **Solução:** clonar por HTTPS. Para dar push depois, cadastrar a chave em
    https://github.com/settings/keys e trocar o remote com
    `git remote set-url origin git@github.com:l177126/elasnocongressobot.git`
    (ou usar um Personal Access Token no HTTPS).
- Remote `upstream` aponta para `institutoazmina/elasnocongressobot` apenas para
  leitura (push desativado com `git remote set-url --push upstream DISABLED`),
  para não enviar nada ao repositório original por engano.
- Branch de trabalho criada: `teste-ambiente` (a partir de `master`, commit `79dc78a`).

## Passo 3 — Subir o ambiente

- `cp .env.sample .env` (o `.env` está no `.gitignore`; credenciais ficam com os valores de exemplo).
- `docker compose up -d --build`: build levou ~6 min; a imagem `elasnocongressobot-elasnacamera`
  ocupa **9,36 GB** em disco (torch 2.6.0+cu124, transformers 4.48.0).
  - Avisos `WARNING: The script ... is not on PATH` durante o `pip install` são inofensivos
    (o `Dockerfile` adiciona `/home/app/.local/bin` ao PATH logo depois).
- `docker ps`: `elasnacamera` e `redis` rodando. `docker exec redis redis-cli ping` → `PONG`.

### Problemas encontrados ao verificar o container (afetam o passo 4)

1. **Scrapy não importa.**
   `ImportError: cannot import name '_safe_chars' from 'w3lib.url'`.
   - **Causa:** `requirements.txt` fixa `scrapy==2.12.0`, mas não fixa a dependência `w3lib`;
     o pip instala a mais nova (2.5.0), que removeu `_safe_chars`.
   - **Teste:** em containers descartáveis, scrapy 2.12.0 importa com w3lib 2.2.1, 2.3.1 e 2.4.1.
   - **Solução aplicada:** linha `w3lib<2.5` no `requirements.txt` + `docker compose up -d --build`
     (rebuild ~6 min, pois o pip reinstala tudo). Ficou w3lib 2.4.1; `scrapy list` mostra `camara` e `senado`.
2. **Permissão negada nas pastas montadas** (`dados/`, `logs/`, `src/`).
   - **Causa:** dentro do container o processo roda como `app` (UID 1000); no host as pastas
     pertencem a `larissaasena` (UID 1001). O volume `./:/usr/src/app/` mantém os donos do host.
   - Afeta: o spider grava `src/camara_AAAAMMDD.csv` e o `run.sh` grava em `logs/`.
   - **Solução aplicada:** ACL no host dando escrita ao UID 1000, sem mudar arquivos versionados:
     `setfacl -R -m u:1000:rwX -m d:u:1000:rwX dados logs src`
     (o `d:` faz arquivos novos herdarem a permissão; para desfazer: `setfacl -R -b dados logs src`).
     Teste: `touch` em `dados/`, `logs/` e `src/` funciona dentro do container.

## Passo 4 — Rodar os scrapers e verificar

Comando (igual ao `run.sh`, com saída nos logs):
`docker exec elasnacamera bash -c "cd src && python3 -m scrapy crawl camara 1>> ../logs/crawl_camara.log 2>> ../logs/crawl_camara.err.log"`

**Observação sobre o plano:** os CSVs **não** vão para `dados/`; cada spider grava
`src/camara_AAAAMMDD.csv` e `src/senado_AAAAMMDD.csv` (e o `.gitignore` já ignora esses arquivos).
A data do nome vem do relógio do container, que está em **UTC** (domingo 23h57 em Brasília
virou `20261012`). O log do Scrapy vai para o stderr, ou seja, para `logs/crawl_*.err.log`;
o `crawl_*.log` fica vazio.

### Problema 3 — Scrapy não consegue baixar nada (Twisted novo demais)
- Primeira execução terminou em 3 s com `EXIT=1` e CSV vazio. Em `logs/crawl_camara.err.log`:
  `ImportError: cannot import name '_setAcceptableProtocols' from 'twisted.internet._sslverify'`.
- **Causa:** mesma do problema 1: dependência do Scrapy não fixada; o pip instalou Twisted 26.4.0.
- **Teste:** em containers descartáveis, o downloader do Scrapy importa com Twisted 24.11.0 e 25.5.0.
- **Solução:** linha `Twisted<26` no `requirements.txt` + rebuild (instala 25.5.0).
- **Lição:** o `requirements.txt` só fixa as dependências diretas; as indiretas mudam com o tempo.
  Uma solução mais robusta seria um arquivo de *constraints* / lock com todas as versões.

### Câmara — funcionou
- Período coletado: ontem até amanhã (`dataInicio=2026-10-11&dataFim=2026-10-13`).
- ~12 s, 5 requisições, todas 200. A API devolveu 2 proposições; o filtro de temas
  (`spiders/theme_assert.py`) manteve 1.
- CSV com 41 colunas. Linha conferida: **PL 2076/2026**, autor Nikolas Ferreira (Deputado(a)),
  ementa sobre abuso, assédio e exploração sexual no esporte, situação "Pronta para Pauta",
  temas "assédio, exploração sexual, assédio, sexual, criança".
  - Detalhe: o tema "assédio" aparece repetido na coluna `temas` (bug pequeno do `assert_theme`).

### Senado — funcionou (com observações)
- O spider busca só **ontem** (`materia/tramitando?data=AAAAMMDD`). No domingo a API devolveu 1 matéria
  (veto sobre fundo de exportação), fora dos temas → CSV vazio, **comportamento correto**.
- Para testar com um dia útil, rodamos o spider com a data de 09/10/2026 trocando só a URL inicial
  por um script descartável (sem alterar o repositório): 48 matérias → **4 relevantes** no CSV
  (ex.: PL 2770/2025, Senador Romário, ECA; PL 3028/2025, parto humanizado), ~30 s.
- `robots.txt` do Senado responde 403; o Scrapy trata como "sem restrições" e segue.
- **Atenção (risco para o projeto):** a resposta da API traz um aviso de descontinuação:
  `DataDepreciacao 2025-03-18`, `DataDesativacaoCompleta 2026-02-01`,
  substituto `https://legis.senado.leg.br/dadosabertos/processo`. O serviço ainda responde,
  mas pode sair do ar a qualquer momento. Boa candidata a melhoria nas próximas etapas.

### Problema 4 — permissão no sentido contrário (host não edita arquivos do container)
- Arquivos criados pelo container (CSVs, logs, `__pycache__`) pertencem ao UID 1000;
  o usuário do host (1001) não consegue editá-los nem mudar suas ACLs.
- **Solução:** ACL padrão também para o UID 1001 nas pastas
  (`setfacl -R -m u:1001:rwX -m d:u:1001:rwX dados logs src`) e, para os arquivos que já existiam,
  `chown` para 1001 feito como root dentro do container
  (`docker exec -u root elasnacamera chown -R 1001:1001 logs src dados`); o UID 1000 continua
  com acesso pela ACL herdada.

### Verificação final (imagem limpa, após rebuild com `Twisted<26`)
- Versões no container: Scrapy 2.12.0, Twisted 25.5.0, w3lib 2.4.1.
- `scrapy crawl camara` e `scrapy crawl senado` com os comandos oficiais: ambos `EXIT=0`,
  `finish_reason: finished` (~9 s e ~16 s). Câmara: 1 item; Senado: 0 itens (ontem foi domingo).
- O usuário do host consegue editar os arquivos em `logs/` e `src/`.

## Passo 5 — Modificação de teste: remover temas repetidos

- **Problema observado no passo 4:** a coluna `temas` do CSV repetia termos
  (Câmara: `assédio, exploração sexual, assédio, sexual, criança`; Senado: `Criança, criança`).
  Causa: `assert_theme` (em `src/elasnocongresso/spiders/theme_assert.py`) devolvia todas as
  ocorrências encontradas pela regex, inclusive repetidas e com maiúsculas diferentes.
- **Mudança (2 linhas):** remover repetidos sem diferenciar maiúsculas/minúsculas, mantendo a ordem:
  `temas = list(dict.fromkeys(match.lower() for match in matches))`.
  Os temas passam a sair sempre em minúsculas. A coluna `temas` só é lida por nome em `df_config.py`,
  então nada mais no código depende do formato antigo.
- Relacionada à issue #52 do projeto ("Corrigir inconsistências na classificação temática").
- **Resultado:**
  - Câmara, PL 2076/2026: `assédio, exploração sexual, assédio, sexual, criança` →
    `assédio, exploração sexual, sexual, criança`.
  - Senado (09/10), PL 2770/2025: `Criança, criança` → `criança`.
  - CSV de antes guardado em `dados/camara_antes_modificacao.csv` (ignorado pelo git) para o vídeo.
- **Reverter:** `git revert <commit>` ou `git checkout master -- src/elasnocongresso/spiders/theme_assert.py`.
