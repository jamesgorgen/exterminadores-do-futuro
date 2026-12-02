# Observatório da Direita no Congresso

Antes chamado "Os exterminadores do futuro" (nome trocado em 1/12/2026, por decisão do James). O domínio exterminadores.com.br, o repositório e os Workers mantêm o nome antigo.

O que a direita faz no Legislativo, todos os dias. Um observatório dos movimentos da direita e da extrema-direita na Câmara e no Senado, a partir dos projetos apresentados e das votações nominais, com os dados oficiais das duas Casas atualizados diariamente.

A versão anterior, da campanha do segundo turno de 2026, está guardada no repositório `exterminadores-arquivo`.

## Como funciona

Um robô roda todo dia às 6h17 (horário de Brasília) no GitHub Actions, de graça para repositórios públicos.

1. Lista os deputados das legislaturas desde 2023 e reconhece os senadores pelos votos e pela autoria.
2. Reúne os projetos de lei (PL, PLP, PEC e PDL) apresentados por deputados e senadores de todos os partidos. Na Câmara, a busca é feita pela autoria de cada deputado. No Senado, quinzena a quinzena, lendo os autores.
   Também reúne os projetos sem autor parlamentar (Poder Executivo, comissões, Mesas, Senado como Casa, tribunais e outros órgãos), que contam na produção legislativa total. Na Câmara, pelos arquivos anuais de proposições e de autores (`proposicoes-AAAA` e `proposicoesAutores-AAAA`), com a API de autores para o que faltar; o ano corrente todo dia e os anteriores uma vez por mês (controle em `estado.json`, campo `semAutor`). No Senado, os projetos sem senador entre os autores. Esses projetos ficam com `a` vazio, `au` (nome do autor) e `ta` (`executivo`, `comissao`, `senado`, `judiciario`, `mp` ou `outro`). Os de rotina recebem `rt` (função `rotinaDe`): `outorga` (atos de outorga, renovação ou anulação de rádio e TV) e `administrativa` (cargos, funções, varas, carreiras e remuneração de servidores das Casas, dos tribunais, do Ministério Público e da Defensoria; escolha de ministro do TCU). Ficam na base, na classificação e na revisão, mas fora da produção do Balanço, contados à parte em `blocos.X.rotina`. Os acordos internacionais contam na produção, porque muitas vezes dividem os grupos.
3. Reúne as votações nominais dos plenários e das comissões. Na Câmara, pelos arquivos anuais completos de votações, votos, orientações e objetos, com a API como reserva. No Senado, pela API de votações de plenário e pela de votações em comissão. Requerimentos (urgência, retirada de pauta), destaques, emendas e pareceres são ligados ao projeto citado na ementa ou na descrição (campo `mp`, função `materiaPrincipal`), e a votação é classificada pela chave desse projeto. Assim a urgência, os destaques e o mérito de um projeto ficam juntos. Votações da Câmara registradas sem matéria ("Aprovado o Requerimento de Urgência", sem dizer de qual projeto) recebem a matéria pela API, a partir do número da proposição no id da votação; a ementa das matérias principais fora da base (anteriores a 2023, medidas provisórias) também é lida, para a classificação. Cache em `dados/materias-votacoes.json`. As votações simbólicas do plenário da Câmara são guardadas à parte, com a matéria e o resultado (a Câmara não publica orientação de bancada para elas).
4. Classifica cada projeto e cada votação pelas pautas de `pautas.js`, com o Claude Haiku. O que já foi classificado não é refeito.
5. Calcula o índice de alinhamento de cada parlamentar e grava tudo na pasta `dados`.

A página (`index.html`) só lê os arquivos da pasta `dados`. Não depende de servidor nem do Worker do Cloudflare.

## Quem é a direita

- **Grupos, definidos pelo partido** (campo `grupos` em `pautas.js`). Extrema-direita reúne PL, Novo e Missão. Direita reúne PP, União Brasil, Republicanos, Podemos e PSD. Centro-direita reúne Cidadania, Avante, Solidariedade, MDB, PRD, PSDB e DC. Esquerda reúne PT, PSOL, PCdoB, PSB, PDT, Rede e PV. Quem não tem partido fica em "Sem partido". A mesma divisão vale para votações, emendas e dossiês.
- **Grupo pelos votos, na Câmara** (desde nov/2026). O grupo de cada deputado com votos suficientes vem da posição estimada pelas votações (`robo/posicoes.py`, pontos ideais, cortes por k-médias); no Senado e para quem tem poucos votos, vale o partido. O eixo mede sobretudo governo contra oposição, por isso há duas correções em `robo/coletar.mjs`: deputado de partido de esquerda fica sempre na esquerda (o PSOL caía na direita por votar contra o governo), e deputado de partido de centro-direita, direita ou extrema-direita que o modelo põe na esquerda fica na centro-direita (campo `pc` em `indice.json`; decisão do James, 1/12/2026, porque votar com o governo não faz dele um parlamentar de esquerda; antes, seguia o modelo). Os grupos pelo partido continuam valendo para votações, emendas e blocos.
- **Posição dos blocos numa votação.** A posição da extrema-direita e a da direita são, cada uma, a maioria dos votos Sim e Não do bloco, quando ao menos 60% dele vota no mesmo sentido. A esquerda é a referência do campo do governo, pela mesma regra.
- **Votações disputadas.** Aquelas em que um dos blocos (extrema-direita ou direita) e a esquerda votam em sentidos opostos.
- **Índices.** Cada parlamentar tem um índice com a extrema-direita e outro com a direita, a porcentagem das votações disputadas em que votou como o bloco. Exige ao menos 10 votações disputadas.
- **Em exercício.** A cada execução o robô baixa a lista atual de deputados (Câmara) e de senadores (Senado) e marca quem está no mandato hoje (campo `ex` em `parlamentares.json` e `indice.json`). Votos e projetos de suplentes que já saíram, licenciados e ex-parlamentares continuam valendo para as votações, mas a lista de parlamentares, os totais por grupo e a bancada dos dossiês estaduais contam só quem está em exercício, ou seja, 513 deputados e 81 senadores. Nas emendas, entram todos os autores do período, inclusive quem já deixou o mandato.
- **Vota com a direita.** Parlamentares da centro-direita, da esquerda ou sem partido cujo maior índice chega a 80% recebem o selo "vota com a direita", e de 60% a 80%, "vota próximo da direita" (campo `al` em `indice.json`; o grupo fica em `cl`).

As regras ficam em `pautas.js` (campo `indice`). Mudanças nelas valem a partir da execução seguinte. Mudanças nos grupos exigem uma execução completa, porque a posição do bloco é gravada em cada votação na hora da coleta.


## Dados abertos (1/12/2026)

Página `dados-abertos.html` (link "Dados abertos" na página inicial), pedida pelo James. `robo/dados_abertos.py` gera, a partir dos JSON públicos de `dados/`, as planilhas `dados/abertos/parlamentares.csv`, `bancadas.csv`, `proposicoes.csv`, `votacoes.csv` e `emendas.csv`, mais `sobre.json` (data de geração e número de linhas). Roda no workflow "Atualizar dados", depois da coleta; só esse workflow grava a pasta. Nada privado entra: sem R2, sem familiares (só a marca `vinculo_indireto_conferido`). Uso livre com citação da fonte. O dicionário das colunas está na própria página (`ARQ`); ao mudar uma coluna no script, mude também lá.

## Pautas e grau

São 16 pautas, listadas em `pautas.js` com a descrição do que entra e do que caracteriza a extrema-direita. Para cada projeto e votação, a IA indica

- se o item faz avançar a pauta da direita (`avanca`), se vai contra ela (`barra`) ou se não trata de nenhuma;
- quais pautas, de uma a três;
- o grau, direita ou extrema-direita, quando o item faz avançar a pauta;
- um motivo curto.

O grau vale para o projeto ou para a votação, e nunca para a pessoa. A classificação lê só a ementa e aparece na página com a marca IA.

Para refazer todas as classificações depois de mudar as pautas, troque `VERSAO_CLASSIFICACAO` em `robo/coletar.mjs` e rode o robô.

O grau passa por uma segunda etapa, com instruções próprias, só para os itens que fazem avançar a pauta da direita. Essa etapa segue os critérios da equipe por tema, revisa as pautas (até três), diz se a IA tem certeza alta ou baixa e recebe como exemplos as correções já feitas pela equipe (até 300). Cada item é lido pelo modelo rápido (`MODELO`). O modelo mais forte (`MODELO_GRAU`) relê só os itens em que o rápido se declara inseguro, e nesses vale a leitura do mais forte. A certeza tem três níveis. É alta quando o modelo rápido está seguro, ou quando o mais forte confirma o grau e está seguro. É "grau" quando os dois veem pauta da direita e a dúvida fica só entre direita e extrema-direita, caso em que a revisão humana é opcional. É baixa, e exige revisão humana, quando há dúvida sobre ser ou não pauta da direita. Um erro 400 da API da Anthropic interrompe a etapa na hora e aparece no registro com a mensagem recebida, o que costuma indicar saldo de créditos esgotado. A cada 100 correções novas (`PASSO_REGRAS`), o modelo mais forte deduz de novo as regras que a equipe aplica, grava em `dados/regras-equipe.json`, e o robô refaz o grau sozinho. Essa reclassificação só refaz os itens sem certeza alta que a equipe ainda não corrigiu (os corrigidos não passam pela IA, porque a correção prevalece) e só acontece uma vez por semana, na execução agendada de segunda-feira, ou quando o robô é disparado à mão com a opção "reclassificar" marcada; nas demais execuções o robô só gradua os itens novos, com as regras já guardadas, para economizar créditos. O arquivo anual de votações da Câmara costuma chegar com atraso, e o robô completa pela API os dias seguintes à última votação do arquivo. Quando o Senado recusa a consulta de um mês de votações, o robô tenta de semana em semana. O workflow manual "Avaliar a triagem" (`robo/avaliar.mjs`) mede a concordância da IA com as correções da equipe e serve para testar mudanças antes de adotá-las. Para refazer apenas o grau à mão, troque `VERSAO_GRAU` em `robo/coletar.mjs`.

Na página de revisão, as filas mostram por padrão só os itens que exigem revisão. Os de dúvida só de grau aparecem ao escolher "Inclui dúvida só de grau". Os de certeza alta vão direto para o site com a marca IA e podem ser vistos escolhendo "Todos, até os de certeza alta". Para medir a taxa de erro desses itens, a opção "Amostra do mês" sorteia 50 projetos e 50 votações de certeza alta (direita e extrema-direita juntas). O sorteio depende só do mês, então é o mesmo para toda a equipe e muda no mês seguinte. A amostra mostra também os itens já conferidos, com a contagem do andamento no topo da lista.

A lista "A classificar pela equipe" é a primeira da página de revisão. Ela reúne os itens que ninguém da equipe conferiu ainda, com ou sem leitura da IA, sem as homenagens (mesma regra do robô, por `taxonomia.js` e `robo/motor.js`) e sem a rotina, para que a equipe classifique direto, sem esperar a IA. O filtro de período ("Protocolados de … até …") vale para todas as listas, menos a busca em "Todos", as proposições-chave e a amostra do mês. Usa a data de protocolo (apresentação) do projeto; nas votações, a da última votação ligada à matéria. Começa no corte de 30/09/2026 (constante `CORTE`), sem data final, e tem atalhos para "Desde 30/09/2026", "Últimos 7 dias" e "Todo o período"; com as duas datas, a equipe trabalha uma semana de cada vez. A escolha fica guardada no navegador. As listas vêm do protocolo mais recente para o mais antigo. O cartão mostra a data e a situação da última movimentação. Os itens classificados pela equipe e ainda sem leitura da IA não vão para a IA (`classificarPendentes` em `robo/coletar.mjs`), o que poupa créditos.

## Arquivos

| Arquivo | Para que serve |
|---|---|
| `index.html` | A página |
| `pautas.js` | Pautas, núcleo e regras do índice |
| `correcoes.json` | Correções da equipe à classificação da IA |
| `revisao.html` | Página de revisão da triagem, para a equipe |
| `dossie.html` | Dossiês para imprimir (parlamentar e estado) |
| `dossies/` | Dossiês especiais (páginas estáticas com o PDF ao lado), listados na lista `ESPECIAIS` de `dossie.html` |
| `emendas.html` | Módulo de emendas parlamentares |
| `robo/emendas.py` | Gera os dados do módulo de emendas |
| `robo/motor.js` | Funções de busca e de classificação por tema, usadas pelo robô |
| `taxonomia.js` | Temas e áreas usados para marcar os assuntos das ementas |
| `robo/coletar.mjs` | O robô de coleta |
| `robo/pdfs.mjs` e `.github/workflows/dossies.yml` | Geram todo dia 1º os dossiês dos 27 estados em PDF e publicam em Releases do repositório; a página de dossiês aponta para o último mês |
| `.github/workflows/atualizar.yml` | O agendamento do robô no GitHub Actions |
| `compartilhar.jpg` | Imagem da prévia do link |
| `CNAME` | Domínio exterminadores.com.br |
| `dados/` | Gerada pelo robô (não edite à mão) |

Na pasta `dados`

| Arquivo | Conteúdo |
|---|---|
| `resumo.json` | Totais e números por pauta |
| `indice.json` | Índice e contagens de cada parlamentar |
| `proposicoes-direita.json` | Projetos que fazem avançar alguma pauta |
| `proposicoes-todas.json` | Todos os projetos em versão leve (ementa resumida, autores, classificação), para a busca da aba Proposições, que abre em "Todos os projetos" e carrega o arquivo só quando a aba é aberta |
| `votacoes-resumo.json` | Todas as votações nominais, sem os votos individuais |
| `votacoes-AAAA.json` | Votações do ano com o voto de cada parlamentar |
| `relatorias.json` | Relatorias do Senado desde 2023: matéria, relator, comissão e datas de designação e de saída. Os relatores em exercício também vão para `rl` em `proposicoes-direita.json` |
| `relatorias-camara.json` | Relatorias da Câmara desde 2023, lidas das tramitações pelo script `robo/relatorias-camara.mjs` (workflow "Relatorias da Câmara", diário): proposição, deputado, órgão, data da designação, data do parecer e se a relatoria está em andamento |
| `votos-disputadas.json` | Voto de cada parlamentar nas votações disputadas, uma letra por votação, usado pelo dossiê parlamentar |
| `proposicoes-AAAA.json` | Todos os projetos do ano, inclusive os do Poder Executivo, de comissões e de outros órgãos (`au`, `ta`) |
| `votacoes-simbolicas-AAAA.json` | Votações simbólicas do plenário da Câmara no ano: matéria e resultado |
| `votacoes-chave.json` | Votações-chave escolhidas pela equipe: para cada matéria, todas as votações ligadas a ela, o placar de cada grupo, a orientação do governo e da oposição e, por parlamentar, uma letra por votação |
| `classificacoes.json` | Classificações já feitas pela IA |
| `parlamentares.json` | Cadastro de deputados e senadores |
| `diagnostico.json` | Amostras dos dados brutos, contagens e erros da última execução. Em `numeracao`, as lacunas na numeração das proposições das últimas duas semanas; muitas de uma vez viram erro, sinal de falha na coleta |
| `estado.json` | Controle interno do robô |
| `verificados.json` | Opcional. Casos conferidos pela equipe, mantidos à mão |

## Publicação

1. **Arquivos.** Suba para o repositório `exterminadores-do-futuro` os arquivos desta pasta. Os arquivos da versão anterior (`config.js`, `promessas.js`, `projetos.json`, `triagens.json` e o `motor.js` da raiz) foram retirados.
2. **Agendamento.** Crie o arquivo `.github/workflows/atualizar.yml`. Pelo site do GitHub, use Add file, Create new file, escreva o caminho completo no nome do arquivo e cole o conteúdo.
3. **Chave da Anthropic.** Em Settings, Secrets and variables, Actions, crie o segredo `ANTHROPIC_API_KEY`.
4. **Primeira execução.** Em Actions, Atualizar dados, Run workflow, escolha `completo`. A primeira execução reúne a legislatura inteira e leva cerca de 20 minutos. As seguintes rodam sozinhas todo dia e levam poucos minutos.

## Emendas parlamentares

A página `emendas.html` mostra para onde os parlamentares destinam as emendas individuais ao Orçamento, de 2023 em diante, em quatro partes. A primeira compara como cada grupo divide o dinheiro. A segunda mostra onze áreas (saúde, transferências especiais Pix, educação, assistência social, urbanismo, agricultura, esporte e lazer, segurança e defesa, cultura, direitos da cidadania e outras funções). A terceira mostra a distribuição por estado e por município, com um mapa dos municípios (malha do IBGE em `dados/municipios.topo.json`), a ficha de cada estado e município e a origem do dinheiro por grupo. O mapa usa os pagamentos a prefeituras, fundos municipais e entidades locais, ligados ao município pelo nome e pela UF, e fica em `dados/emendas-municipios.json`. O valor por habitante dos municípios depende de `dados/populacao-municipios.json`, que o robô tenta baixar do IBGE a cada execução (`robo/populacao.py`). A quarta traz o perfil de cada parlamentar, com municípios, entidades favorecidas e convênios. As áreas são comparadas pela fatia do dinheiro de cada grupo e pela parcela de parlamentares que destinaram algo, e não por médias, porque a cota de emendas é igual dentro de cada Casa e as médias por área são distorcidas por poucos valores altos.

- **Grupos, definidos só pelo partido.** São os mesmos das votações (extrema-direita, direita, centro-direita, esquerda e sem partido). A lista fica no início de `robo/emendas.py` (`GRUPOS`) e precisa acompanhar a de `pautas.js`.
- **Atualização.** O agendamento `.github/workflows/emendas.yml` roda toda segunda-feira, baixa o arquivo de emendas do Portal da Transparência, gera `dados/emendas.json` com `robo/emendas.py` e grava no repositório. Se o download falhar, os dados anteriores continuam no ar. Também pode ser disparado à mão, em Actions, Atualizar emendas, informando outro endereço do arquivo, se for preciso.
- **Ligação dos autores.** Os autores são ligados pelo nome aos parlamentares de `dados/parlamentares.json`, o que cobre cerca de 91% do valor.



O jeito mais simples é a página de revisão, em https://exterminadores.com.br/revisao.html (não aparece no site nem nos buscadores). Ela mostra os projetos e as votações em filas (o que a IA marcou como direita, como extrema-direita, como contra a pauta, o que descartou e o que a equipe já conferiu), com botões para sentido, grau e pautas, um campo de nota e atalhos de teclado. As alterações ficam guardadas no navegador até alguém clicar em Salvar no site, que grava tudo no `correcoes.json` de uma vez.

Para salvar, cada pessoa precisa de uma chave de acesso do GitHub com permissão Contents, Read and write, só neste repositório. A própria página explica como criar, em Acesso ao GitHub. A pessoa precisa ser colaboradora do repositório (Settings, Collaborators).

Também é possível editar o arquivo à mão, como descrito abaixo.

Quando a IA errar, corrija no arquivo `correcoes.json`, na raiz do repositório. Pelo site do GitHub, abra o arquivo, clique no lápis, edite e salve com Commit changes. O robô roda sozinho ao salvar e o site se atualiza em poucos minutos. O item corrigido aparece com o selo "Conferido pela equipe" no lugar de "IA".

A chave é a do projeto (`PL 682/2024`) ou, para votações sem matéria, a da votação (`V:C:2585316-23`). Uma correção de projeto vale também para as votações desse projeto. Todos os campos são opcionais e só substituem o que for informado.

- `s`, sentido. `avanca` (faz avançar a pauta da direita), `barra` (vai contra ela) ou `""` (tira o item da lista).
- `p`, pautas, pelos identificadores de `pautas.js`, por exemplo `["armas"]`.
- `g`, grau. `direita` ou `extrema`.
- `m`, texto que aparece como "Checagem da equipe".
- `lote`, `1` para confirmações em bloco, feitas sem leitura item a item (por exemplo, os 672 projetos contra a pauta de autoria do PT, PSOL e PV confirmados em 18/11/2026). Valem no site com o selo "Classificado por IA", e não "Conferido pela equipe", e ficam fora dos exemplos e da contagem de correções que orientam a IA e do gabarito de `robo/avaliar.mjs`. Quem revisar um desses itens na página de revisão grava uma correção comum, sem a marca.

```json
{ "correcoes": {
  "PL 682/2024": { "s": "barra", "p": ["armas"], "m": "Restringe registros de CACs." },
  "PL 1148/2023": { "s": "" },
  "PL 2289/2025": { "g": "extrema" }
} }
```

Cuidado com as vírgulas e as aspas. Se o arquivo ficar com erro de formato, as correções deixam de valer e o erro aparece em `dados/diagnostico.json`.

## Balanço

`resumo.json` traz o campo `blocos`, calculado por `calcularBlocos` em `robo/coletar.mjs`, com os totais por Casa (`C`, `S`) e somados (`T`). Para cada grupo (extrema, direita, centro, esquerda): projetos pelo primeiro autor (`prop`), projetos com pauta da direita (`pauta`), parlamentares que passaram pelo grupo (`membros`), votações em que o grupo teve maioria definida (`vot`) e em quantas essa maioria ficou do lado vencedor (`venceu`). Também traz, por grupo, os projetos com situação conhecida (`comSit`), aprovados em ao menos uma Casa ou transformados em lei (`aprovada`), transformados em lei (`lei`) e arquivados (`arquivada`), e por tema (`temas`) o total, os aprovados e, por grupo, projetos, aprovados e projetos com pauta da direita. `resumo.json` também leva os nomes dos temas e cadernos (`temas`). Os projetos sem autor parlamentar contam em `prop` e nos demais totais da Casa e aparecem à parte no campo `fora` (projetos, pauta, situação e `tipos`, a contagem por tipo de autor). A aba Balanço do site lê esses números e mostra a linha "Executivo e outros".

## Votações-chave

A equipe escolhe as votações-chave na página de revisão (botão "Marcar como votação-chave" em cada projeto ou votação) ou à mão no campo `votacoesChave` de `correcoes.json`, pela chave da matéria (`"PL 4675/2025": { "t": "título curto", "nota": "por que importa" }`). O robô junta todas as votações ligadas à matéria, nominais e simbólicas, e grava `dados/votacoes-chave.json`. No site, o cartão de cada projeto tem o botão para as votações dele (urgência, destaques e mérito, pelo campo `mp`), e o de cada votação, o botão para o projeto; os endereços são `?p=PL 4675/2025` e `?vm=PL 4675/2025`. As proposições-chave do site (campo `proposicoesChave` de `correcoes.json`, antes `votacoesChave`; arquivo de saída `dados/votacoes-chave.json`) aparecem na aba Balanço (placar de cada grupo) e na ficha de cada parlamentar (o voto e se acompanhou o governo). Na Câmara, a referência é a orientação oficial do governo; no Senado, que não publica orientações nos dados abertos, é a posição da esquerda.

## Situações das proposições

`robo/situacoes.mjs` (workflow "Situações das proposições", todo dia, sem IA) lê a situação atual de cada proposição nos arquivos anuais de proposições da Câmara e na lista de processos do Senado e grava `dados/situacoes.json`. Cada item traz a categoria (`t` em tramitação, `p` aprovada em ao menos uma Casa, `l` virou lei, `a` arquivada, retirada ou prejudicada), o índice do texto da situação em `descricoes` e a data. A regra que converte o texto em categoria está na função `categoria`.

## Biografias

O script `robo/biografias.mjs` (workflow "Biografias", toda segunda-feira e à mão) escreve a biografia de cada parlamentar do índice. Os fatos vêm da API da Câmara (dados pessoais, profissões, ocupações, mandatos externos, histórico de partidos), da API do Senado (dados, mandatos, formação, profissão, cargos, filiações) e do verbete da Wikipédia em português. O Haiku escreve o texto e o modelo forte refaz só quando o Haiku indica dúvida, em geral sobre a identidade do verbete ou um conflito sobre o mandato atual.

- `dados/biografias.json` guarda, por parlamentar, o texto (`b`), as fontes (`f`), o modelo, a data e uma marca da versão dos dados e das instruções (`h`). Só refaz quando essa marca muda.
- `dados/biografias-amostra.json` guarda a última amostra gerada com a opção "amostra".
- `biografias-correcoes.json`, na raiz, guarda as versões revisadas pela equipe na página `revisao-biografias.html`. Elas prevalecem no site e nunca voltam para a IA.
- O site não mostra fotos dos parlamentares. A ficha leva ao perfil oficial na Câmara ou no Senado.

## Casos verificados

Para destacar casos conferidos pela equipe, crie `dados/verificados.json` neste formato. O robô não mexe nesse arquivo.

```json
{ "casos": {
  "PL 1234/2025": { "chave": "PL 1234/2025", "casa": ["C"], "data": "2025-05-10", "ementa": "Texto da ementa",
    "autores": ["C204554"], "i": 2489123, "nota": "Texto da checagem da equipe",
    "x": { "s": "avanca", "p": ["armas"], "g": "direita" } }
} }
```

## Bancadas temáticas

A triagem do enquadramento dos parlamentares em exercício em dez bancadas (agronegócio, pauta religiosa, segurança e armas, mídia, mineração, setor financeiro, saúde privada, educação privada, bets e apostas e plataformas digitais) fica fora do site público, num Worker da Cloudflare protegido pelo Cloudflare Access, porque mostra vínculos de familiares e terceiros.

- **Robô sem IA.** `robo/bancadas.py` soma, para cada parlamentar e bancada, sinais de vínculo (empresas do próprio parlamentar, bens declarados ao TSE, ocupação declarada e nome de urna e, na mídia, sociedades diretas e vínculos indiretos do levantamento de mídia) e de atuação (projetos e votos classificados nas pautas da bancada, projetos e relatorias sobre o tema, frentes parlamentares da Câmara e emendas). Grava `bancadas/bancadas.json` no bucket privado do R2. Workflow "Bancadas": dias 3 e 17 de cada mês e sempre que mudam as regras ou o robô.
- **Regras** em `bancadas-regras.json`: atividades (CNAE), termos, ocupações, nomes de urna, pautas, frentes, pesos e limites de cada bancada. Os termos são expressões regulares sobre o texto em maiúsculas e sem acentos.
- **Enquadramento.** Núcleo tem vínculo e atuação; aliado tem atuação específica sem vínculo; interesse sem atuação tem vínculo e pouca atuação; dúvida tem sinais fracos ou contraditórios. Votos, parcela de emendas por área e frentes acompanham a ideologia ou são assinados em massa e não bastam sozinhos. Quem atua mais contra a pauta do que a favor, sem vínculo, fica de fora.
- **Voto a favor da pauta.** Quando a votação aprova o texto de um projeto ou a urgência dele, o voto a favor da pauta da bancada vem da classificação da matéria (faz avançar a pauta: sim; barra: não). Em destaques, emendas e outros procedimentos, vale o voto da maioria da direita. Assim, votações em que a direita se dividiu ou votou contra a própria pauta não invertem o sinal.
- **Decisões da equipe valem sempre.** Quem a equipe enquadrou continua na triagem e na bancada mesmo que, com dados novos, a regra deixe de apontar a pessoa; o cartão avisa.
- **Alinhamento de votos, à parte.** O robô lista quem vota com a pauta da bancada em 80% ou mais das votações ligadas a ela sem ser do núcleo nem aliado (`alinhados` em `bancadas/bancadas.json`), na aba "Votam com a bancada" da triagem. Não entra no enquadramento.
- **Página pública** `bancadas.html` (de volta ao ar em 1/12/2026, por decisão do James, enquanto a equipe confere o que falta). Publicadas (`"publicar": true`): agronegócio, religiosa, segurança, mídia, mineração, garimpo e madeira, saúde e bets. Plataformas, financeiro e educação foram publicadas em 1/12/2026 (educação com todos os casos conferidos pela equipe). Todas as onze bancadas estão no ar. Núcleo conferido pela equipe com vínculo indireto (familiares, sócios ou terceiros) recebe a marca `vi` e, na ficha, a linha "Vínculo indireto conferido pela equipe", sem os detalhes, não publicados por impedimento legal (decisão do James, 1/12/2026). A página mostra núcleo e aliados conferidos pela equipe ou enquadrados pela regra sem dúvida, com evidências públicas do próprio parlamentar; casos pendentes ficam de fora e são contados no aviso de conferência em andamento. Salvaguarda: núcleo pela regra sem nenhuma evidência pública de vínculo (só indícios de familiares ou terceiros) não é publicado até a equipe conferir. Desde 1/12/2026, a página abre com um "Panorama" (tamanho de cada bancada com núcleo e aliados, parcela da extrema-direita em cada uma comparada com a do Congresso, lido de `dados/indice.json`, e quantos parlamentares estão em uma, duas, três ou quatro ou mais bancadas, com tabela), e cada bancada tem um ícone (`bancadas-icones.js`, função `iconeBancada`), usado nos botões, no título, nas fichas da página e na ficha do parlamentar da página inicial, que lista as bancadas publicadas de que ele faz parte. Núcleo e aliados usam dois tons do verde-azulado da marca (`--c-nuc`, `--c-ali`), com tons próprios no modo escuro. O método da página explica o recorte (PT e PSOL fora) e a calibração das regras pelas decisões da equipe.
- **Uma empresa, uma bancada** (decisão do James, 1/12/2026). Empresa por atividade secundária não soma vínculo (`pesos.empresa_secundaria` = 0; aparece só como informação na triagem), e cada empresa do parlamentar conta só na bancada do prefixo de CNAE mais específico da atividade principal (`dono_cnae` em `robo/bancadas.py`): extração de gemas e de ouro é garimpo e madeira, não mineração; planos de saúde é saúde, não financeiro; produção florestal é garimpo e madeira, não agro. Veio da pesquisa na web sobre os seis parlamentares no núcleo de 4 bancadas ou mais, que achou empresas contadas em duas ou três bancadas; os 13 rebaixamentos de núcleo para aliado aprovados foram gravados como decisões por `robo/analises/registrar_rebaixamentos.py`, com nota do motivo.
- **PT e PSOL fora de todas as bancadas** (`excluir_sempre` nas regras; decisão do James, 30/11/2026). Parlamentares desses partidos ficam como "não pertence" em todas as bancadas, acima da regra e das decisões da equipe. As decisões antigas ficam guardadas em `decisoes.json`, mas o robô as ignora; o registro da execução mostra quantas foram deixadas de lado. A lista sai em `excluidos_partido` de `bancadas/bancadas.json`, e os scripts de cards (`bancada_card.py`, `bancada_card_seguranca.py`) a usam. Na triagem, o cartão traz o selo "Não pertence: PT/PSOL". Os demais partidos de esquerda (PCdoB, PSB, PDT, Rede, PV) continuam indo para a triagem.
- **Enquadramento automático** (`automatico` e `nucleo_automatico` nas regras; decisão do James, 30/11/2026). Tirado das decisões da equipe pela análise `robo/analises/bancada_criterio_nucleo.py`: a equipe separa o núcleo pelo vínculo com o setor, não pelos votos, e quase só tira da bancada quem é de partido de esquerda ou atua contra a pauta. Nas bancadas com `nucleo_automatico` (agro, religiosa, segurança, mídia e, desde 30/11/2026, garimpo e madeira, saúde e bets, que usam o critério do modo de sugestão, com 91%, 91% e 86% de acerto; desde 1/12/2026, financeiro, com o critério próprio confirmado em 20 decisões novas, com 89% de acerto), quem iria para a triagem passa a ser membro sem triagem, exceto partidos de esquerda, quem tem sinais contrários sem vínculo e quem vota com a pauta abaixo de 35% com vínculo fraco. É núcleo quem tem o sinal que define o núcleo na bancada: agro, empresa própria no setor ou vínculo somado a partir de 5; religiosa, ocupação ou nome de urna religioso, empresa no setor ou vínculo a partir de 3; segurança, posto ou cargo no nome ou na ocupação, ou titular ou presidente de comissão temática; mídia, dois ou mais indícios de familiares ou terceiros, ou vínculo a partir de 6. Os demais membros são aliados. Plataformas e as bancadas sem decisões da equipe seguem a regra comum. A evidência aparece como "Enquadramento automático", e a decisão da equipe na triagem prevalece. A análise `bancada_teste_regra.py` mede a concordância com a triagem.
- **Modo de sugestão** (`automatico.sugestao_padrao` e, por bancada, `nucleo_sugerido`; decisão do James, 30/11/2026). Nas bancadas sem `nucleo_automatico` e sem `sem_sugestao` (mineração e educação; educação com `nucleo_sugerido` ajustado às decisões da equipe em 1/12/2026, mas reprovado na confirmação, com 68% de acerto em 21 decisões novas, porque mantinha na bancada quem a equipe tirou: segue com a equipe), os casos da triagem recebem uma sugestão de núcleo ou aliado, com os mesmos filtros do enquadramento automático e, por padrão, núcleo para quem tem empresa própria no setor, vínculo somado a partir de 3 ou dois indícios de familiares ou terceiros. A sugestão não decide: aparece no cartão (selo "Sugestão", com o motivo) e a equipe confirma ou muda. A lista "Equipe diverge da sugestão" mostra os casos já decididos em que a decisão difere, Plataformas tem `sem_sugestao` (decisão do James, 30/11/2026): as plataformas são quase todas estrangeiras e não há vínculo societário de parlamentares com elas, então o núcleo é definido pela equipe, por um critério próprio em desenvolvimento (no máximo, parlamentares que vivem do meio digital). Depois de uma amostra de 30 a 40 decisões por bancada, `bancada_teste_regra.py` (regra S) mede a concordância; com 75% ou mais, a bancada pode passar para `nucleo_automatico`, e `bancada_criterio_nucleo.py` mostra o sinal que a equipe usou, para ajustar `nucleo_sugerido`.
- **Triagem.** `cloudflare/triagem` (página `index.html` e `worker.js`), publicada pelo workflow "Publicar a triagem" com o segredo `CLOUDFLARE_API_TOKEN`. A equipe entra com o e-mail cadastrado no Access, decide (núcleo, aliado, não pertence, incerto) e marca as proposições-chave (22/11/2026; antes, votações-chave): o projeto (PEC, PDL, PL ou PLP) é marcado como favorável ou contrário à pauta da bancada, e todas as votações de plenário do texto e da urgência dele contam em dobro, inclusive as futuras; destaques e emendas não entram. Bastam duas votações (`chave_minimo`). A aba "Proposições-chave" traz as marcadas, as sugeridas pelo robô (`sugestoes` em `bancadas/bancadas.json`: projetos ligados à bancada em que a extrema-direita e a esquerda votaram de lados opostos, com aviso quando a extrema-direita votou ao contrário da classificação) e as demais candidatas, e aceita qualquer projeto pelo número, mesmo sem sugestão ou sem classificação. O botão "Ver resumo" (ou Enter no campo) mostra, a partir dos dados públicos do site, a ementa, a autoria, a classificação da IA, as votações nominais e o lado da extrema-direita, com uma sugestão de marcação e avisos quando a classificação e o voto divergem ou quando o projeto não é da pauta da bancada. "Não é chave" grava `X`: o projeto sai das sugestões e das candidatas, não conta e fica na lista de descartadas, de onde pode voltar. Marcações em `proposicoes` de `bancadas/decisoes.json`; as antigas, por votação (`votacoes`), são convertidas pelo robô e pela análise `bancada_migrar_chaves.py`. Decisões em `bancadas/decisoes.json` no R2, com autor e data, e uma cópia de cada gravação em `bancadas/historico/`.
- **Núcleo por nome e votos** (`nucleo_por_nome` nas regras de uma bancada; hoje só na de segurança, 30/11/2026). Quem tem posto ou cargo no nome de urna do TSE ou no nome parlamentar (a lista `urna` da bancada: Delegado, Coronel, Sargento etc.) e vota com a pauta em pelo menos `votos_minimo` (80%) dos votos entra no núcleo sem passar pela triagem. Partidos em `excluir_partidos` (PT, PSOL, PCdoB, PSB, PDT, Rede, PV) seguem a regra comum e vão para a triagem. A decisão da equipe na triagem continua prevalecendo. A evidência aparece como "Núcleo por nome e votos".

## Comparador de textos

Página `comparador.html` (aba "Comparador"), aberta ao público desde 25/11/2026. Compara duas versões de uma proposição (projeto, parecer, substitutivo, emenda, redação final) da Câmara ou do Senado, ou dois PDFs enviados pelo visitante, artigo por artigo.

- **Busca no navegador.** A página consulta direto as APIs abertas da Câmara (`/proposicoes`, `/relacionadas`) e do Senado (`/processo`) e lista as versões com texto publicado. Opções: Câmara e Senado (padrão; como o número é o mesmo nas duas Casas, junta as versões das duas em ordem de data e permite comparar textos de Casas diferentes, com aviso nos textos recebidos da outra Casa), só Câmara ou só Senado. A busca por palavras procura nas ementas de `dados/proposicoes-todas.json` (legislatura atual, desde 2023); sem resultado na Câmara, recorre à API da Câmara. Sigla inexistente (ex.: PLC) mostra os projetos com o mesmo número e ano.
- **Worker público** `cloudflare/comparador` (sem Access), em https://comparador-exterminadores.gorgen-james.workers.dev, publicado pelo workflow "Publicar o comparador". Recebe pedidos e PDFs enviados e serve a lista e os resultados. Tudo fica no bucket privado do R2, prefixo `comparador/`: `pedidos/`, `envios/` (PDFs enviados), `fontes/` (PDFs baixados das Casas), `resultados/`, `indice.json` e `cota/`.
- **Limite.** Comparação nova e envio de PDFs só com cadastro na Minha área (decisão do James, 25/11/2026): uma comparação nova por semana (segunda a domingo, horário de Brasília) por conta, em `comparador/cota/semana-AAAA-MM-DD/u-<id da conta>`. Abrir comparações prontas e pedir uma que já existe são livres, sem cadastro. Teto geral de 300 comparações novas por mês (`LIMITE_GLOBAL_MES` em `cloudflare/comparador/wrangler.toml`), contado em `comparador/global/AAAA-MM/`. Quando o pedido falha de vez, o robô devolve a cota.
- **Robô** `robo/comparador/fila.py`, workflow "Comparador" a cada 5 minutos. Baixa os PDFs, extrai o texto (`pdftotext`; leitura óptica com `ocrmypdf` se o PDF for imagem), tira cabeçalhos e rodapés repetidos nas bordas das páginas, escolhe o trecho com mais artigos (num parecer, o substitutivo), emparelha artigos e dispositivos (`motor.py`, sem IA), detecta trocas de nome repetidas e calcula as diferenças. A IA (`analise.py`, Claude Sonnet) recebe só as diferenças e devolve conclusão, resumo, balanço e, por artigo, mérito ou redação, etiquetas e nota. As comparações prontas entram direto na lista pública (decisão do James), com o alerta de que não substituem a revisão humana.
- **Comparações iniciais** em `robo/comparador/semente.json` (PL 4675/2025: original, substitutivo de julho e de novembro).
- **Retirar uma comparação:** acrescentar o identificador (16 caracteres, o `?c=` do endereço) em `robo/comparador/remover.txt`. O robô apaga o resultado e tira da lista.
- **Limites:** só textos articulados ("Art. 1º"); mudanças nos títulos de capítulos e seções não aparecem; textos reescritos por inteiro viram artigos suprimidos e novos; a leitura óptica pode errar.

## Minha área (contas de usuário)

Página `conta.html` (aba "Minha área") e `privacidade.html`, desde 25/11/2026. Cadastro aberto a qualquer pessoa, só com o e-mail e sem senha (decisões do James): o link de acesso chega por e-mail, vale 20 minutos e uma vez; a sessão vale 90 dias e se renova a cada uso (no máximo uma gravação por dia; decisão do James, 25/11/2026), e fica no navegador (`localStorage`, chave `ext-sessao`), enviada no cabeçalho `Authorization`, porque o site e o Worker ficam em domínios diferentes.

- **Worker** `cloudflare/comparador` (o mesmo do comparador): rotas `/api/conta/*`. Dados no R2, prefixo `contas/`: `usuarios/<id>.json` (e-mail, consentimento com versão e data, hashes das sessões, comparações pedidas), `links/<hash>.json`, `sessoes/<hash>.json` e `limite/<hora>/…` (até 10 pedidos de link por hora por IP, guardado como hash com sal, e 4 por e-mail). O robô do comparador apaga contadores com mais de 2 horas, links com mais de 1 dia e sessões vencidas.
- **E-mail** pelo Cloudflare Email Service (binding `EMAIL`, remetente acesso@exterminadores.com.br), incluído no Workers Paid: 3.000 por mês, depois US$ 0,35 por mil. Exige o domínio habilitado para envio no painel da Cloudflare (Email Service > Email Sending).
- **LGPD:** consentimento destacado no cadastro (versão em `CONSENTIMENTO` no Worker e na política); a pessoa baixa os dados e apaga a conta sozinha na Minha área; fora do cadastro, só circulam os dados técnicos descritos na seção 2 da política.
- **Cotas:** serviços com IA só com cadastro (comparador: uma nova por semana). Serviços sem IA: acompanhamento de até 3 projetos sem cadastro (só push, ligado ao aparelho) e até 100 com cadastro (push e e-mail); dossiê sob medida com até 3 projetos sem cadastro e até 30 com cadastro.
- **Acompanhamento de projetos** (`cloudflare/comparador/acomp.js`, `avisos.js`, `sw.js`, `manifest.webmanifest`): seguir projetos na Minha área ou no comparador ("Acompanhar este projeto"). Consentimento específico na primeira vez, porque a lista pode indicar opinião política (dado sensível). Tarefa agendada do Worker a cada hora (minuto 17): consulta a Câmara (`/proposicoes/{id}` e `/relacionadas`) e o Senado (`/processo/{id}`) para cada projeto do índice `acomp/indice.json`, compara com `acomp/estado/` e gera avisos de nova movimentação e de novo texto. Push pelo padrão Web Push com VAPID (chaves em `acomp/config/vapid.json`), sem conteúdo: o `sw.js` busca os avisos em `/api/avisos`. Resumo por e-mail às 19h de Brasília (remetente avisos@), com link de descadastro. Situação da última execução em `/api/acomp/status`. No iPhone, o push exige o site instalado na tela de início.
- **Governo federal no Balanço** (desde 25/11/2026): `robo/governo.mjs` (rodado pelo workflow das situações) grava `dados/governo-fontes.json` com as medidas provisórias desde 2023 e a situação de cada uma (lei, perdeu a validade, rejeitada, aprovada, em vigor) e a orientação do líder do governo nas votações de plenário do Senado (casada com a base pelo sequencial da votação). `calcularGoverno` em `robo/coletar.mjs` põe em `resumo.json` (campo `governo`) o funil dos projetos do Executivo por tipo, as MPs (crédito extraordinário à parte), a taxa de vitórias da orientação do governo por Casa e ano, a mesma taxa quando a extrema-direita votou contra o governo e as derrotas recentes. Na Câmara, a orientação vem do campo `ori` das votações (bancada "Governo"). Atenção: o campo `gv` das votações é a posição da esquerda (grupo de referência), não do governo. Desde 25/11/2026, onde não há orientação formal no plenário, entra o voto do líder do governo na data (conta separada, `governo.lider`), com os líderes em `governo-fontes.json` (`lideres`: API da Câmara, serviço de lideranças do Senado e, para Jaques Wagner até 24/6/2026, registro fixo em `robo/governo.mjs` a partir do noticiário). `governo.lacunas` conta, por Casa e ano, as votações com orientação formal, pelo líder, liberadas ou obstruídas, de plenário sem posição e de comissões sem orientação. Cada parte da seção traz uma nota de fontes.
- **Conta sem limites** (decisão do James, 25/11/2026): a conta do responsável pelo observatório não tem cota semanal de comparações, limite de pedidos de link, limite de itens acompanhados nem de itens por dossiê. Fica em `ISENTOS` no `worker.js`, pelo id da conta (hash do e-mail, sem o e-mail no código). Ela tem teto mensal próprio de 300 comparações novas (`LIMITE_DONO_MES` no `wrangler.toml`), contado em `comparador/global-dono/AAAA-MM/`, à parte do teto dos demais usuários (`LIMITE_GLOBAL_MES`). Na página inicial, a Minha área saiu das abas e virou um botão dourado no canto superior direito da abertura, que reaparece no fim da barra de abas presa no topo depois que a pessoa rola a página. `/api/cota`, `/api/conta` e `/api/acomp/lista` devolvem `isento: true`, e o site guarda isso na sessão local para soltar os limites dos dossiês.
- **Acompanhamento de parlamentares** (`cloudflare/comparador/parl.js`, desde 25/11/2026): chaves `dep:<id da Câmara>` e `sen:<código do Senado>` nas mesmas listas e no mesmo índice dos projetos; limites de 3 sem cadastro e 30 com cadastro, separados dos de projetos. A cada hora, lê a atividade registrada: Câmara (proposições de autoria, votos nominais de plenário e comissões, discursos, partido e situação no mandato) e Senado (proposições de autoria, relatorias, votos nominais de plenário, pronunciamentos, partido). Os votos da Câmara são lidos uma vez por execução para todos (até 60 votações novas por hora, registro em `acomp/cam-votacoes.json`). Janela de três dias e lista de eventos já vistos no estado de cada parlamentar; a primeira leitura só guarda o estado. Teto de 700 chamadas externas por execução, com rodízio dos parlamentares que não couberem. A API da Câmara não publica relatorias por deputado. Consentimento na versão `2026-11-25.2`, que inclui parlamentares: quem consentiu antes (só projetos) concorda de novo. Seleção na aba Parlamentares, botão "Acompanhar" na ficha, formulário e lista na Minha área, dossiê de vários parlamentares (`dossie.html?tipo=parlamentares&ids=C…,S…`, até 3 sem cadastro e 10 com cadastro) e seção "Atividade nos últimos 30 dias" no dossiê de parlamentar, consultada na hora.
- **Seleção na aba Proposições** (`index.html`, desde 25/11/2026): caixa "Selecionar" em cada projeto e barra fixa com "Acompanhar" (janela com consentimento e ativação do push) e "Gerar dossiê" (até 3 sem cadastro, 30 com cadastro). A seleção vale em qualquer página ou filtro e fica em `sessionStorage` (`ext-sel-prop`). Chave do projeto: Câmara pelo id da proposição (`it.i`); Senado procurado na hora pelo id do processo (`Avisos.resolver`).
- **Política de privacidade** reescrita em 25/11/2026 a partir do texto da LGPD: controlador e encarregado identificados, tabela de bases legais, visita sem cadastro (GitHub Pages, Cloudflare Web Analytics, Google Fonts, APIs das Casas), PDFs públicos, dados de parlamentares (art. 4º, II, a, e art. 7º, §§ 3º e 4º), transferência internacional, retenção, direitos do art. 18, recusa do consentimento, crianças e incidentes.
- **Dossiê sob medida** (`dossie.html?tipo=projetos&ids=camara:ID,senado:ID`): gerado no navegador com as APIs das duas Casas e a lista do comparador; situação, últimas movimentações, versões do texto, votações (Câmara) e comparações prontas.

## Custos

O GitHub Actions é gratuito para repositório público. A IA custa cerca de 2 dólares na primeira execução completa e centavos por dia depois. No comparador, cada comparação nova custa da ordem de dez a trinta centavos de dólar (Sonnet, só as diferenças). Vale definir um limite mensal de gasto no console da Anthropic.

## Limites conhecidos

- A classificação lê só a ementa e serve como triagem.
- Votações simbólicas e secretas ficam de fora dos índices, porque não há registro do voto de cada parlamentar. As simbólicas do plenário da Câmara aparecem nas votações-chave só com o resultado; as do Senado não aparecem.
- Nos projetos da Câmara, o partido do autor é o mais recente. Nas votações, é o da data do voto.
- Votações secretas do Senado (autoridades, embaixadores) ficam de fora.
- Se uma consulta ao Senado falhar numa execução completa, a execução diária só refaz os últimos 45 dias. Uma nova execução completa recupera o que faltou.
