# Passagem de sessão (17/11/2026, com acréscimos de 21/11, 24/11, 26/11 e 1/12)

Esta seção resume a sessão de 30/10 a 17/11. O histórico anterior está no arquivo PASSAGEM.md da área de arquivos do projeto no Claude.

## Onde está tudo
- Código e dados: repositório `jamesgorgen/exterminadores-do-futuro`, publicado em exterminadores.com.br (GitHub Pages). O `LEIA-ME.md` do repositório descreve robôs, arquivos e páginas.
- Segredo `ANTHROPIC_API_KEY` no GitHub. O workflow "Testar a chave da API" confere se ela funciona.
- Commits terminam com as linhas Co-Authored-By e Claude-Session.

## O que foi feito nesta fase
- **Relatorias da Câmara** em `dados/relatorias-camara.json` e arquivos por deputado em `dados/relatorias-camara/`.
- **Biografias** (`robo/biografias.mjs`, só Haiku, toda segunda). 750 de 751 prontas. Revisão em `revisao-biografias.html` com botão Aprovar; correções em `biografias-correcoes.json`.
- **Ficha do parlamentar** em janela que fecha sem perder a lista.
- **Aba Balanço** (produção da direita e da extrema-direita sobre o total, situação das proposições, temas) e **Dossiê do Congresso** na aba Dossiês. Situações em `dados/situacoes.json` (robô diário).
- **Grupos pelas votações** (caminho 3). Câmara pelo modelo de pontos ideais (`robo/posicoes.py`, toda segunda; página `posicoes.html`); Senado pelo partido. Totais em exercício em 1/12, depois das duas correções descritas em "Grupos políticos" abaixo: extrema 116, direita 137, centro-direita 198, esquerda 142, sem partido 1.
- Retiradas as menções aos "Cadernos do Futuro" (usar temas ou assuntos). Seletores corrigidos no celular.
- **Identidade visual** conceito D (Congresso com a linha pontilhada chegando). Arquivos em `imagens/`.
- **Posts para o Instagram** (apresentação, posições, proposições, emendas). O card de emendas do primeiro post tem números antigos (R$ 52,5 bi, 62%, R$ 84,7 bi; atuais R$ 50,5 bi, 59%, R$ 85,4 bi).
- **Cloudflare** Web Analytics ativo. Proteção conferida em 17/11: proxy ligado, SSL Full, Always Use HTTPS e Bot Fight Mode. Com o proxy, o "DNS check" do GitHub Pages falha sempre, o que é esperado. Não usar Full (strict), porque o GitHub não emite certificado próprio com o proxy ligado.

- **MPs reapresentadas como PL** (26/11, critério do Ademir): MP que caducou e teve o conteúdo reapresentado em PL do Executivo ou do líder do governo (Câmara ou Senado, no período de cada liderança) conta uma vez só, pela MP, com o destino do PL (categorias `reapLei` e `reapTram` em `governo.mpv`); PL do Executivo que repete MP sai da conta de projetos. Pares automáticos com ementas praticamente iguais (similaridade ≥ 0,85); os demais em `dados/mp-reapresentadas.json` (`confirmados`/`descartados`), mantido pela equipe. Candidatos em `resumo.json` → `governo.reapresentadas.aConfirmar`. Resultado em 26/11: 29 MPs reapresentadas, 19 viraram lei por PL; PL do Executivo cai de 91 para 81.
- **Governo federal × blocos** (25/11): a parte 3 da seção Governo federal do Balanço ganhou a tabela "Sozinha ou com a direita" (vitórias do governo quando só a extrema-direita vota contra, quando a direita se divide e quando os dois blocos votam contra; blocos pelo partido na data, coesão de 60%) e o tamanho atual de cada bloco. Campos novos em `resumo.json` → `governo.blocos`, `governo.tamanho`, `governo.nDerrotasJuntos` e `dr` nas derrotas, calculados em `calcularGoverno`. Base do carrossel "Governo federal no Congresso" (card 3: 99% × 6% na Câmara; 100% × 6% no Senado).

## PLP 299/2026 (ajuste fiscal), análise em andamento
- Dois documentos para a equipe (Claude Docs):
  - "PLP 299/2026 no Congresso: votos, empresas dos parlamentares e benefícios fiscais" — https://claude.ai/artifact/KQxug2ZJvGstyRTMLiNdzi
  - "PLP 299/2026: os 594 parlamentares que votam, suas empresas e os benefícios fiscais" (versão principal, só os 81 senadores e 513 deputados em exercício) — https://claude.ai/artifact/6PhZ8CpqoY6FtkRkZu2m1W
- Dados: votos em `robo/analises/plp299_votos.csv` (urgência 40×38, substitutivo 45×31, 12/11). Extração com `robo/analises/plp299_tudo.py` pelo workflow "Análises avulsas" (cerca de 1 hora). A saída fica no ramo `analises-saida-plp299_tudo` do repositório (os artefatos do GitHub não baixam daqui). Análise local com `robo/analises/plp299_analise.py`.
- Método: sócios do CNPJ (nome civil + 6 dígitos do CPF do TSE), atividade pela consulta pública de CNPJ, benefícios na DIRBI (2024–2026) e ECF (2023+). Compensações por empresa estão sob sigilo fiscal.
- Achados principais: 323 dos 594 são sócios de empresas (932 ativas). No Senado, apoio de 73% entre os sem empresa e 46% entre os com empresa, diferença concentrada na direita. Indústria e comércio têm 78% dos R$ 366,5 bi da DIRBI em 2025. Na Câmara, 70% da direita e 19% da esquerda têm empresa; onze deputados com benefícios, quase todos pelo Perse (Magda Mofatto, R$ 57 mi).
- **Dossiê especial no site** (17/11): `dossies/plp-299-2026.html` e `.pdf`, convertidos do documento principal sem a marca da plataforma, listados em "Dossiês especiais" na página de dossiês. Ao atualizar o documento, refazer a página e o PDF e trocar a linha de versão em `ESPECIAIS`.
- **Próximo passo:** atualizar os dois documentos com o resultado dos destaques de 17/11, sobretudo o do Republicanos (Alan Rick) que retira a restrição às compensações. Depois, a votação na Câmara. Oferecida uma planilha com todas as empresas de cada parlamentar.

## Mídia e parlamentares (17/11)
- **Base da Receita e do TSE no Cloudflare R2** (bucket privado `exterminadores-dados`; segredos `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY` no GitHub). Espelho por `robo/analises/receita_r2.py` (CNPJ do mês atual completo, Sócios de mai/2023, TSE 2018/2022/2026; ~9,3 GB, 1h24). Workflow "Espelho no R2" (`.github/workflows/espelho-r2.yml`) roda nos dias 18 e 28; depois de copiar o mês novo inteiro apaga o anterior (mantém os Sócios do mês mais antigo). Índice no ramo `espelho-r2`.
- **Análises avulsas** rodam também quando `robo/analises/fila.txt` muda no main (primeira linha = script), porque o token desta sessão não aciona workflows. Limite de 6 h. O GitHub recusa arquivos acima de 100 MB: saídas grandes vão compactadas (.json.gz).
- `robo/analises/midia3.py` (versão final; midia.py e midia2.py são tentativas anteriores) gera o universo de emissoras e jornais e os cruzamentos; saída no ramo `analises-saida-midia3`. `robo/analises/midia_analise.py <saída> <saída do plp299_tudo>` calcula os vínculos por faixa. A planilha com os vínculos (indícios de parentesco e laranjas) foi entregue ao James na conversa e **não** deve ir para o repositório público.
- Resultado: 50 parlamentares em exercício com vínculo direto, 54 com indireto forte, 28 por sobrenome. Os ramos `analises-saida-midia` e `analises-saida-midia2` são de execuções que travaram e podem ser apagados.
- Gabinetes do Senado: `robo/analises/midia_senado.py` (ramo `analises-saida-midia_senado`); copiar `gabinetes_senado_x_midia.json` para a pasta da saída antes de rodar `midia_analise.py`.

## Bancadas temáticas (18/11)
- Robô `robo/bancadas.py` (sem IA), regras em `bancadas-regras.json`, workflow "Bancadas". Escopo definido pelo James: inclui aliados. Como os familiares importam, a triagem saiu do GitHub e foi para a Cloudflare: Worker `cloudflare/triagem` (workflow "Publicar a triagem"), dados e decisões no R2 (`bancadas/`). Descrição no LEIA-ME.
- Para ligar: o James cria o token de Workers e o segredo `CLOUDFLARE_API_TOKEN`, liga o Access no Worker com os e-mails da equipe e informa o nome da equipe do Zero Trust e a AUD, que vão em `cloudflare/triagem/wrangler.toml` (`ACCESS_TEAM`, `ACCESS_AUD`). Sem isso o Worker responde 503.
- Familiares por enquanto só na mídia (vínculos indiretos do levantamento de mídia). Fase 2: o mesmo cruzamento por setor, e as bases novas: titulares da ANM, lista da Secretaria de Prêmios e Apostas (a MP 1.394/2026 proibiu as apostas de quota fixa), operadoras da ANS, instituições do Banco Central, mantenedoras do e-MEC e doações de campanha de sócios de empresas do setor. Depois, exibir o enquadramento aprovado na ficha do parlamentar.

- 21/11: triagem da bancada de plataformas digitais concluída pela equipe (49 parlamentares: 26 núcleo, 23 aliados; 39 deputados e 10 senadores). Segue fora do site por decisão do James; os totais, sem nomes, saem pela análise avulsa `robo/analises/bancada_card.py` (variáveis BANCADA e VOTACAO).
- 21/11, noite: (1) 529 votações da Câmara sem matéria recuperadas pela API (a urgência do PL 2630/2020, de 25/04/2023, estava sem matéria e sem classificação); (2) votações-chave do site: PL 2630/2020 e PL 2338/2023 (este sem votação nominal até agora); (3) decisões da equipe mantidas quando a regra deixa de apontar a pessoa (6 casos na bancada de plataformas, que passa a 55); (4) aba "Votam com a bancada" na triagem. Decidido pelo James: urgências valem como votações-chave das bancadas quando o projeto não teve votação de mérito, e o mínimo caiu para 2; marcadas em plataformas as urgências do PL 2630 e do PL 4675 (voto esperado: não), pela análise `bancada_marcar_chave.py`. Ocupação do TSE não serve para influenciadores (lista fechada, sem a categoria).
- 22/11, madrugada: com as urgências como votações-chave e o voto pela classificação da matéria, a bancada de plataformas ganhou 102 casos novos para triagem; 36 deputados votam com a pauta sem pertencer à bancada. Votações do tema plataformas com classificação a revisar: PL 2088/2023 (clima), PL 4709/2025 (golpe do falso advogado), PL 1329/2024, PL 3630/2025 e PL 3821/2024. A API da Câmara recusou conexões do GitHub numa execução das bancadas (cancelada por tempo); a seguinte passou.
- 22/11: "votação-chave" virou "proposição-chave" (decisão do James), no site e na triagem. Na triagem, a equipe marca o projeto como favorável ou contrário à pauta e todas as votações do texto e da urgência dele contam; o robô sugere, por bancada, os projetos em que extrema-direita e esquerda votaram de lados opostos. Mídia, saúde privada e educação privada ainda não têm sugestões (nenhuma votação polarizada ligada a elas). Corrigido também: decisões da bancada madeira_garimpo não eram aceitas pelo Worker (o id tem "_").
- Página pública das bancadas retirada do ar em 18/11 e **recolocada em 1/12** (ver a seção seguinte).

## Bancadas: critérios, triagem concluída e publicação (30/11 e 1/12)
- **Triagem concluída em 1/12** nas onze bancadas, todas publicadas em `bancadas.html` (443 parlamentares em pelo menos uma). Nada pendente na triagem.
- **Critério do núcleo** (decisão do James, 30/11): segue o que a equipe já fazia, medido em `robo/analises/bancada_criterio_nucleo.py`: núcleo = vínculo com o setor, não votos. A regra que o James propôs (projeto, comissão, frente, empresa e 80% de votos) foi testada em `bancada_teste_regra.py` e descartada (acertava 9% a 49%). Votos e frentes não separam núcleo de aliado.
- **Enquadramento automático** (`nucleo_automatico` em `bancadas-regras.json`) em agro, religiosa, segurança, mídia, garimpo e madeira, saúde, bets e financeiro. Quem tem sinal é membro; é núcleo quem tem o vínculo da bancada (agro: empresa ou vínculo ≥ 5; religiosa: identidade ou empresa; segurança: posto/cargo ou comissão; mídia: 2 indícios de familiares ou vínculo ≥ 6; demais: empresa, vínculo ≥ 3 ou 2 indícios de familiares; financeiro: empresa ou 1 indício de familiar, sem contar doações). Vão para a triagem: partidos de esquerda, quem atua contra a pauta sem vínculo e quem vota < 35% com a pauta e tem vínculo fraco. A decisão da equipe sempre prevalece.
- **Modo de sugestão** (`sugestao_padrao`, `nucleo_sugerido`) em mineração e educação: a regra sugere, a equipe decide. Educação foi reprovada na confirmação (68% em 21 decisões novas) e segue manual. Plataformas tem `sem_sugestao`: as plataformas são estrangeiras, não há vínculo societário; o núcleo é critério da equipe (em desenvolvimento; no máximo, quem vive do meio digital). O James não quer a marcação "vive do meio digital".
- **PT e PSOL fora de todas as bancadas** (`excluir_sempre`; decisão do James, 30/11), acima da regra e da equipe. As 22 decisões antigas deles ficam guardadas, mas não valem. Os demais partidos de esquerda passam pela triagem.
- **Uma empresa, uma bancada** (1/12): atividade secundária não soma vínculo (`pesos.empresa_secundaria` = 0) e cada empresa conta só na bancada do CNAE mais específico (`dono_cnae`). Veio da pesquisa na web sobre os 6 parlamentares no núcleo de 4+ bancadas; 13 rebaixamentos para aliado aprovados pelo James gravados por `robo/analises/registrar_rebaixamentos.py` (por "Claude, aprovado por James Görgen"). Hoje só Ricardo Barros está no núcleo de 4 bancadas, com vínculos documentados.
- **Página pública**: panorama com gráficos (tamanho, peso da extrema-direita, sobreposição), ícones por bancada (`bancadas-icones.js`, também na ficha do parlamentar em `index.html`), método atualizado, nota de recorte (PT e PSOL). Salvaguarda: núcleo pela regra sem evidência pública de vínculo não é publicado até a equipe conferir. Núcleo conferido com vínculo indireto mostra "Vínculo indireto conferido pela equipe", sem detalhes (impedimento legal; decisão do James).
- **Triagem** (Worker `cloudflare/triagem`): listas novas "Em 4 bancadas ou mais", "No núcleo de 4 bancadas ou mais", "Retidos no site" e "Equipe diverge da sugestão"; cartões com botões para ir ao mesmo parlamentar em outra bancada; selos de sugestão e de PT/PSOL. Erro "Failed to fetch" ao salvar = login do Access expirado (recarregar; as decisões ficam no navegador).
- Análises avulsas úteis: `bancada_teste_regra.py` (concordância das regras com a equipe), `bancada_criterio_nucleo.py` (sinais que separam núcleo de aliado), `bancada_conferencia_nova.py` (acerto só nas decisões novas, variável DESDE), `bancada_pendentes.py`, `bancada_multinucleo.py`. Saída só com contagens; nomes só no R2.
- O James não tem tempo para revisões caso a caso; acha normal um parlamentar ser aliado de várias bancadas.

## Grupos políticos (1/12)
- O grupo da Câmara vem do modelo de votos (`robo/posicoes.py`), que mede sobretudo governo contra oposição. Duas correções em `robo/coletar.mjs`: partido de esquerda fica sempre na esquerda (nov/2026), e, desde 1/12, partido de centro-direita, direita ou extrema-direita nunca vai para a esquerda: fica na centro-direita (campo `pc`; 16 deputados em exercício, 9 do Republicanos). Explicado na ficha, em `bancadas.html`, em `posicoes.html` e no LEIA-ME.
- Ponto em aberto para o James: pelo modelo, 134 dos 216 deputados de partidos de direita caem na centro-direita; vale validar os cortes da escala.

## Revisão geral de 1/12
- Corrigidos: aba Balanço e topo da página inicial transbordavam no celular; mapa de emendas passou a carregar só perto da seção; semana do Senado sem votação (API responde 400) virou aviso em `diagnostico.json` (`avisos`), não erro; texto da página de posições; cache do Python fora do repositório (`.gitignore`).
- Dossiês estaduais: o agendamento de 1/12 não rodou (o GitHub descartou). Rodados à mão em 1/12; o workflow ganhou reservas nos dias 2 e 3, que só geram os PDFs se os do mês não tiverem saído. Rodar à mão: Actions > "Dossiês estaduais em PDF" > Run workflow.
- Sugestões ainda sem decisão: plano para a nova legislatura (fev/2027); poucas proposições-chave (6); cruzamento das bancadas com as emendas.

## Entregas da noite de 1/12 (pedidas pelo James)
- **Nome:** "Observatório da Direita no Congresso" em todas as páginas, e-mails, manifesto, imagens de compartilhamento e marca. Slogan: "O que a direita faz no Legislativo, todos os dias" (trocado de "Congresso" para não repetir o título). Domínio, repositório e Workers mantêm o nome antigo.
- **Bancadas nos dossiês:** seção de bancadas no dossiê do parlamentar, do estado e do Congresso (`dossie.html`); PDFs estaduais regenerados.
- **Avisos por bancada:** `robo/bancadas_novidades.py` (workflow "Atualizar dados") grava `dados/bancadas-novidades.json` com os projetos novos do setor e as votações nominais deles nas últimas três semanas, com o voto do núcleo e dos aliados. O Worker (`acomp.js`, chaves `ban:<id>`) avisa quem acompanha; limites de 3 sem cadastro e 11 (todas) com cadastro. Botão "Acompanhar esta bancada" e lista "Novidades do setor" em `bancadas.html`; lista "Bancadas acompanhadas" em `conta.html`. Consentimento do acompanhamento passou à versão 2026-12-01 (inclui bancadas); a política de privacidade foi revista. O setor é reconhecido pelos mesmos termos de `bancadas-regras.json`, então pode haver ruído (por exemplo, "segurança" em projetos de saúde).
- **Dados abertos:** `dados-abertos.html` e `robo/dados_abertos.py` (ver LEIA-ME).
- **Datas de atualização:** `atualizado.js` mostra, em horário de Brasília, a data dos dados em cada página.
- **Reavaliação da IA (run 46775251779, 2/12):** 906 casos decididos pela equipe desde a última avaliação. Acordo na classificação em três níveis (fora, direita, extrema): Haiku 53%, Opus 60%; nos casos de certeza alta, 64% e 77%. Só na pergunta "faz avançar a pauta da direita ou não": Haiku 75%, Opus 84%. A maior divergência é de grau: a equipe marcou extrema-direita e a IA, direita (156 casos no Haiku). A amostra é a fila de revisão, que concentra os casos difíceis, e por isso não deve ser publicada como taxa de acerto do site; a medida pública deve vir da "Amostra do mês". A avaliação parou por falta de crédito na API da Anthropic (Opus respondeu 828 de 906).

## Projetos do Executivo, votações ligadas e votações-chave (21/11)
- Motivo: o PL 4675/2025 (Mercados Digitais, do Poder Executivo) não aparecia na revisão, porque o robô só coletava projetos de parlamentares. A urgência dele (18/03/2026, 276 a 186) estava na base como REQ 4612/2025.
- `robo/coletar.mjs` agora coleta os projetos sem autor parlamentar (Executivo, comissões, Senado como Casa, tribunais, outros órgãos) e eles **contam na produção legislativa** (decisão do James). Campos `au` e `ta`; no Balanço, linha "Executivo e outros" e campo `fora` em `resumo.blocos`.
- Requerimentos, destaques e emendas ficam sob a matéria principal (`mp`, `materiaPrincipal`). 1.266 votações passaram a ficar ligadas a um projeto. A classificação da votação é a do projeto.
- Votações-chave: campo `votacoesChave` em `correcoes.json` (já com PL 4675/2025 e PLP 299/2026), botão na revisão, saída `dados/votacoes-chave.json`, seção no Balanço e na ficha do parlamentar.
- Votações simbólicas do plenário da Câmara em `dados/votacoes-simbolicas-AAAA.json`, com matéria e resultado. Conferido com os dados reais em 21/11: a Câmara não publica orientação de bancada nas simbólicas.
- Correção de 21/11: projetos de senador que chegam à Câmara ("Senado Federal - Fulano") e autores "(S/Partido/AP)" no Senado eram tratados como sem autor parlamentar; 30 projetos voltaram para os senadores.
- A primeira execução depois disso lê o Senado desde 2023 e os arquivos da Câmara de todos os anos; demora mais e classifica algumas centenas de itens novos com a IA.
- Proposições de rotina sem autor parlamentar ficam fora da produção (decisão do James, 21/11): outorgas de rádio e TV (2.313, quase todas da Comissão de Comunicação) e pautas administrativas (33). Os acordos internacionais (118) contam na produção, por decisão do James, porque muitas vezes dividem os grupos. Campo `rt`. Possível uso: cruzar as outorgas com os vínculos de mídia.
- Aba Proposições abre em "Todos os projetos" (`dados/proposicoes-todas.json`, versão leve); busca aceita "4.675". Projeto e votações ligados nos dois sentidos (botões nos cartões, endereços `?p=` e `?vm=`).
- A Câmara adiou o PL 4675/2025 para 27/11. Quando o mérito for votado, entra sozinho na votação-chave.

## Triagem das proposições por período (24/11)
- Página de revisão: lista "A classificar pela equipe" (itens não conferidos, sem homenagens e sem rotina) e filtro por data de protocolo ("Protocolados de … até …"), com corte padrão em 30/09/2026 e atalho para os últimos 7 dias. A primeira versão usava a data da última movimentação, mas trazia milhares de projetos antigos com passos burocráticos de tramitação (redistribuições em massa em novembro), e o James pediu a troca pelo protocolo. Em 24/11 eram 440 projetos a classificar protocolados desde o corte. Detalhes no LEIA-ME.
- Corrigido `robo/situacoes.mjs`: o arquivo anual da Câmara traz a data do último status em `ultimoStatus.data`, e o robô lia `dataHora`, por isso 27.297 projetos da Câmara estavam sem data. As datas foram preenchidas em `dados/situacoes.json` a partir dos arquivos anuais em 24/11; ainda faltam 1.196.
- O robô não manda para a IA os itens já classificados pela equipe.

## Comparador de textos (25/11)
- Página `comparador.html` com busca de proposições e versões (Câmara e Senado, no navegador) e envio de PDFs; Worker público `cloudflare/comparador`; robô `robo/comparador/fila.py` (workflow "Comparador", a cada 5 min). Detalhes no LEIA-ME.
- Decisões do James: qualquer visitante pode gerar comparações; uma nova por semana por IP, de graça (era uma por mês até a tarde de 25/11); resultados entram direto na lista pública com alerta de revisão humana. Teto geral de 300 por mês, a confirmar com o James.
- Piloto que originou a ferramenta: PL 4675/2025, original × PRLP 1 (julho). O PRLP 2 (substitutivo de novembro) foi protocolado em 23/11, id 2659062; as três comparações estão em `semente.json`.

## Minha área (25/11)
- Etapa 1 no ar: `conta.html`, `privacidade.html`, rotas `/api/conta/*` no Worker do comparador; comparação nova só com cadastro (uma por semana por conta). Decisões do James: login só por link no e-mail; IA só para cadastrados; push e e-mail desde o início; cadastro aberto.
- Pendente do James: habilitar o envio de e-mail do domínio no painel da Cloudflare (Email Service > Email Sending > exterminadores.com.br) e conferir o texto da política de privacidade (encarregado, operadores, transferência internacional).
- Etapas 2 e 3 no ar em 25/11: acompanhamento de projetos (push e resumo por e-mail, tarefa agendada horária no Worker) e dossiê sob medida de projetos. Sessão renovada a cada uso. Detalhes no LEIA-ME.

## Pendências do James
- Critério escrito do núcleo de plataformas, para o método da página de bancadas.
- 2FA no GitHub, Cloudflare e Registro.br e revisão dos tokens dos revisores encaminhadas pelo James em 17/11. Ramo `diag-dns` apagado em 17/11 (esta sessão não consegue apagar ramos; o James apaga pelo site).

## Redes
- Instagram da plataforma: @observatoriodadireita (confirmado em 17/11). O site ainda não traz link para o perfil.

