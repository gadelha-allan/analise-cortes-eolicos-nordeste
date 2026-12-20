# Dicionário de dados

> Descreve as fontes, o grão, as colunas e a qualidade dos dados. Os números vêm do
> [notebook de perfilamento](../analysis/notebooks/01_perfilamento.ipynb), com dados baixados em dezembro de 2026.
> Os conceitos de negócio (razões do corte, modalidades, ressarcimento) estão no [glossário](glossario.md).

## 1. Fontes

Todas vêm do **bucket público do ONS na AWS** (`s3://ons-aws-prod-opendata`), sob licença **CC-BY 4.0**, e são baixadas por `pipeline/ingest/baixar_ons.py`.

| Conjunto no bucket | Nome no projeto | Grão | Período | Linhas | Papel |
| --- | --- | --- | --- | --- | --- |
| `restricao_coff_eolica_tm` | `coff` | id ONS (usina ou conjunto) × meia hora | out/2021 a dez/2026 | 13,7 mi | **Fato principal.** Fonte de verdade dos KPIs. |
| `restricao_coff_eolica_detail_tm` | `coff_det` | usina × meia hora | out/2021 a dez/2026 | 84,3 mi | Detalhe por usina: geração, vento, geração estimada. Não tem a razão do corte. |
| `modalidade_usina` | `modalidade` | usina (cadastro atual) | — | 6.052 | Modalidade de operação (Tipo I, II-B, II-C, III...). |
| `usina_conjunto` | `usina_conj` | usina × conjunto × período | — | — | Relacionamento usina ↔ conjunto, com datas de início e fim. |
| `capacidade-geracao` | `capacidade` | unidade geradora (cadastro atual) | — | 2.208 unidades eólicas | Capacidade instalada (MW). |

- Os dois conjuntos de restrição são **mensais**: um arquivo por mês, publicado em CSV, XLSX e Parquet.
- O bucket é **atualizado diariamente**: o mês corrente cresce a cada dia, e meses anteriores podem ser revisados (o agente pode corrigir a geração no pós-operação).
- Em dezembro de 2026, **todos os 63 meses tinham Parquet**. O pipeline mesmo assim cai para CSV (separador `;`, decimal com ponto) quando um mês não tiver Parquet.

## 2. Grão e chaves

| Tabela | Chave | Única? | Observação |
| --- | --- | --- | --- |
| `coff` | `id_ons` + `din_instante` | **Sim** (0 repetições em 13,7 mi linhas) | `id_ons` é um conjunto de usinas (`CJU_...`, 189 ids) ou uma usina individual (14 ids). |
| `coff_det` | `id_ons` + `din_instante` | **Não**: 37.058 chaves repetidas | Ver problema [Q7](#q7). |
| `capacidade` | `cod_equipamento` (unidade geradora) | Sim | Liga-se às usinas pelo **CEG**, não pelo `id_ons` (ver [Q2](#q2)). |
| `modalidade` | `ceg` | Quase (6.052 linhas, 5.963 CEGs) | Liga-se pelo **CEG**. |

- **Tempo:** `din_instante` marca o **início** de uma meia hora (minutos sempre :00 ou :30). Um mês completo tem 48 × dias instantes por id.
- **Ligação usina ↔ conjunto:** `coff_det.id_ons_conjuntousina` aponta para `coff.id_ons`. Usinas Tipo I e II-B não têm conjunto e aparecem com o próprio `id_ons` nas duas tabelas.
- **Ligação com cadastros:** pelo `ceg` da usina (`coff_det.ceg` ↔ `capacidade.ceg` ↔ `modalidade.ceg`). Todos os 1.086 CEGs da base aparecem na tabela de capacidade.

## 3. Unidades

- Todos os valores de geração, limite, disponibilidade, referência e GNRa estão em **MWmed**: potência média na meia hora.
- **Energia (MWh) = MWmed × 0,5 h.** Exemplo: 100 MWmed numa meia hora = 50 MWh.
- **Confirmação:** a GNRa bate exatamente com `max(referência − geração, 0)` nas 3,1 mi meias horas com limitação (0 divergências), e a geração máxima de cada id fica, na mediana, em 95% da capacidade instalada em MW. Se os valores fossem MWh por meia hora, a geração máxima ficaria perto de 50% da capacidade.
- **Fuso horário:** não documentado. O perfil de corte por hora tem pico entre 8h e 11h e mínimo de madrugada, coerente com **horário de Brasília** (corte energético nas horas de sol). Em UTC, o pico cairia às 5h–8h locais, o que não faz sentido. O Brasil não tem horário de verão desde 2019, então não há horas repetidas ou puladas.

## 4. Colunas

### 4.1 `coff`: restrição por usina ou conjunto (fato principal)

| Coluna | Tipo | Unidade | Descrição | Nulos | Observação |
| --- | --- | --- | --- | --- | --- |
| `id_subsistema` | texto | — | Subsistema elétrico (N, NE, S, SE). | 0% | **Não** usar para filtrar o Nordeste: o MA é subsistema Norte. |
| `nom_subsistema` | texto | — | Nome do subsistema. | 0% | |
| `id_estado` | texto | — | Sigla da UF. | 0% | Filtro do projeto: MA, PI, CE, RN, PB, PE, AL, SE, BA. A base também tem RS, SC e MG. |
| `nom_estado` | texto | — | Nome da UF. | 0% | |
| `nom_usina` | texto | — | Nome da usina ou conjunto. | 0% | Muda em 2 ids (ver [Q19](#q19)). Usar `id_ons` como chave. |
| `id_ons` | texto | — | Identificador ONS da usina ou conjunto. | 0% | Chave. |
| `ceg` | texto | — | Código ANEEL da usina. | 0% | Conjuntos vêm com `-`. |
| `din_instante` | timestamp | — | Início da meia hora. | 0% | Horário de Brasília (inferido). |
| `val_geracao` | decimal | MWmed | Geração verificada (SCADA, ajustável pelo agente). | 0% | 8 negativos; picos impossíveis em 2 ids (ver [Q8](#q8) e [Q9](#q9)). |
| `val_geracaolimitada` | decimal | MWmed | Limite imposto pelo ONS. **Nulo = sem limitação.** Zero = usina desligada por ordem do ONS. | 77,4% | O nulo é informação, não falha. |
| `val_disponibilidade` | decimal | MWmed | Disponibilidade eletromecânica verificada. | 0,16% | Geração passa da disponibilidade em 9,4% das linhas (ver [Q10](#q10)). |
| `val_geracaoreferencia` | decimal | MWmed | Quanto a usina poderia gerar sem limitação (estimativa do ONS). | 0,09% | 786 negativos. |
| `val_geracaoreferenciafinal` | decimal | MWmed | Referência após as regras de apuração, enviada à CCEE para ressarcimento. | 96,4% | O dicionário diz "só em REL"; desde out/2026 aparece também em CNF e ENE (ver [Q15](#q15)). |
| `cod_razaorestricao` | texto | — | Razão do corte: REL, CNF, ENE, PAR. | 77,4% | Uma razão por meia hora, mesmo quando há minutos de mais de uma (ver [Q13](#q13)). PAR não aparece na base. |
| `cod_origemrestricao` | texto | — | Origem: LOC (local) ou SIS (sistêmica). | 77,4% | |
| `dsc_restricao` | texto | — | Detalhe do motivo (texto livre). | 89,0% | Só a partir de set/2025, e 100% preenchido desde então. |
| `id_pontoconexao` | texto | — | Ponto de conexão. | 0% | |
| `nom_pontoconexao` | texto | — | Nome do ponto de conexão. | 0% | |
| `nom_agenteoperador` | texto | — | Agente que opera a usina ou conjunto. | 0% | |
| `val_geracaonaorealizadaapurada` | decimal | MWmed | **GNRa**: `max(referência − geração, 0)` nas meias horas com limitação. | 77,4% | Base do KPI **energia cortada**. Nunca negativa. |
| `num_minutos_rel` | inteiro | minutos | Minutos com restrição REL na meia hora. | 77,4% | |
| `num_minutos_cnf` | inteiro | minutos | Minutos com restrição CNF. | 77,4% | |
| `num_minutos_ene` | inteiro | minutos | Minutos com restrição ENE. | 77,4% | |
| `num_minutos_restricao` | inteiro | minutos | Minutos com restrição de qualquer razão. | 77,4% | Soma das três colunas acima em 100% das linhas. 82 linhas passam de 30 (ver [Q12](#q12)). |

### 4.2 `coff_det`: detalhamento por usina

O dicionário publicado pelo ONS para este conjunto **descreve as colunas do outro conjunto** (ver [Q1](#q1)). As descrições abaixo foram inferidas dos nomes e dos valores, e estão marcadas com *(inferido)*.

| Coluna | Tipo | Unidade | Descrição | Nulos |
| --- | --- | --- | --- | --- |
| `id_subsistema`, `id_estado` | texto | — | Subsistema e UF da usina. | 0% |
| `nom_modalidadeoperacao` | texto | — | Modalidade: Tipo I (7 usinas), Tipo II-B (4) ou Tipo II-C (1.075). *(inferido)* | 0% |
| `nom_conjuntousina`, `id_ons_conjuntousina` | texto | — | Conjunto a que a usina pertence; liga com `coff.id_ons`. Nulo para Tipo I e II-B. *(inferido)* | 1,2% |
| `nom_usina`, `id_ons`, `ceg` | texto | — | Usina individual. | 0% |
| `din_instante` | timestamp | — | Início da meia hora. | 0% |
| `val_ventoverificado` | decimal | m/s | Velocidade do vento medida. *(inferido)* | 0,07% |
| `flg_dadoventoinvalido` | 0/1 | — | 1 = dado de vento inválido. *(inferido)* | 0,03% |
| `flg_dadoventosupervisaoinvalido` | 0/1 | — | 1 = dado de vento da supervisão inválido. *(inferido)* | 0,03% |
| `nom_origemvento` | texto | — | Origem do dado de vento (ex.: "Supervisão"). *(inferido)* | 0% |
| `val_geracaoestimada` | decimal | MWmed | Geração estimada a partir do vento e da curva da usina. *(inferido)* | 0,14% |
| `val_geracaoverificada` | decimal | MWmed | Geração verificada da usina. *(inferido)* | 0,09% |
| `nom_origemgeracaoreferencia` | texto | — | Como a referência foi obtida (ex.: "Curva", "Migrado do SAGIC"). *(inferido)* | 0% |
| `val_geracaoreferenciafinal` | decimal | MWmed | Referência final da usina. *(inferido)* | 96,1% |
| `flg_geracaorestrita` | 0/1 | — | 1 = usina com geração restrita na meia hora. *(inferido)* | 0% |

### 4.3 Cadastros

| Tabela | Colunas usadas | Observação |
| --- | --- | --- |
| `capacidade` | `ceg`, `nom_tipousina`, `nom_modalidadeoperacao`, `val_potenciaefetiva` (MW), `dat_entradaoperacao`, `dat_desativacao` | Uma linha por **unidade geradora**: soma-se por CEG. Só traz usinas que o ONS opera (Tipo I, II-B, II-C): 1.086 usinas eólicas, 34,6 GW. Datas vêm como texto. |
| `modalidade` | `ceg`, `nom_modalidadeoperacao`, `val_potenciaautorizada` (MW), `sts_aneel`, `id_estado` | Inclui as usinas **Tipo III**. Potência autorizada vem como texto. `sts_aneel`: A ativo, I inativo, P previsto, C cancelado, O outros. |
| `usina_conj` | `id_ons_usina`, `id_ons_conjunto`, `dat_iniciorelacionamento`, `dat_fimrelacionamento` | Histórico de qual usina pertenceu a qual conjunto. A UF vem em `estad_id` (não `id_estado`). |

## 5. Quem está na base: cobertura por modalidade

| Modalidade (cadastro `modalidade`, eólicas ativas) | Usinas | Potência autorizada | Na base de cortes? |
| --- | --- | --- | --- |
| Tipo I | 7 | 0,5 GW | Todas |
| Tipo II-B | 5 | 0,2 GW | 4 de 5 |
| Tipo II-C | 1.393 | 46,4 GW | 1.049 (as demais ainda não estão em operação comercial: a capacidade **instalada** da base é 34,6 GW) |
| Tipo III | 70 | 1,1 GW | **Nenhuma** |

- A base confirma a regra de negócio: **só usinas Tipo I, II-B e II-C aparecem nos dados de corte.**
- Nas eólicas, as Tipo III são só ~2% da potência. Ainda assim, o **% de corte** usa como denominador a geração possível **das usinas da base**, para medir o corte sobre quem pode ser cortado.

## 6. Problemas de qualidade encontrados e como tratei

| # | Problema | Evidência | Impacto | Tratamento |
| --- | --- | --- | --- | --- |
| <a id="q1"></a>Q1 | **Dicionário errado no detalhamento.** O dicionário de `restricao_coff_eolica_detail_tm` é praticamente uma cópia do dicionário do outro conjunto. | 17 colunas do dicionário não existem no arquivo; 11 colunas do arquivo não estão no dicionário. | Quem confiar no dicionário vai procurar a razão do corte por usina, que não existe. | Documentei as colunas reais (seção 4.2), com descrições inferidas marcadas. A análise por razão usa `coff`. |
| <a id="q2"></a>Q2 | **Capacidade sem `id_ons`.** O dicionário lista `id_ons`, mas a coluna não existe no arquivo. | Schema do Parquet. | Não dá para ligar capacidade à base pelo id. | Junção pelo **CEG** (`trim`), que casa 1.086 de 1.086 usinas da base. |
| Q3 | **Cadastro de modalidade incompleto e com tipos de texto.** | `id_ons` preenchido em 3.452 de 6.052 linhas; potência autorizada como texto (9 valores não numéricos); valores com espaços sobrando. | Junções e somas erradas. | Junção pelo CEG; `trim` em textos; `try_cast` na potência. |
| Q4 | **Espaços à direita em textos dos cadastros.** | Ex.: `nom_subsistema = 'NORDESTE   '`, `sgl_centrooperacao`. | Filtros por igualdade falham. | `trim` em todas as colunas de texto na camada de staging. |
| <a id="q5"></a>Q5 | **Último mês parcial.** | dez/2026 vai só até o dia 18 (864 de 1.488 meias horas). | Subestima o mês e distorce a variação mensal e anual. | Séries mensais, MoM e YoY usam só **meses completos**. O mês parcial aparece marcado como parcial, se aparecer. |
| Q6 | **Meias horas faltando.** | 123 pares id × mês incompletos (meses fechados), somando 87.216 meias horas: 0,6% das linhas. | Leve subestimação nos ids e meses afetados. | Não imputar. Registrar a completude por id e mês num modelo de qualidade e sinalizar meses com menos de 95% de completude. |
| <a id="q7"></a>Q7 | **Chaves repetidas no detalhamento.** | 37.058 chaves (`id_ons`, `din_instante`) com 2 linhas, em 15 usinas, entre out/2021 e abr/2025. Em 36.330 os valores são idênticos; em 11.232 a usina aparece em dois conjuntos ao mesmo tempo (troca de conjunto). | Soma dupla da geração dessas usinas. | Deduplicar no staging: uma linha por chave, preferindo a que tem `val_geracaoestimada` preenchida e o conjunto vigente no `usina_conj`. Os KPIs vêm de `coff`, que não tem repetição. |
| <a id="q8"></a>Q8 | **Valores negativos.** | `coff`: geração 8 linhas (mín. −1,27), referência 786, disponibilidade 543, limite 5. `coff_det`: geração verificada 1.638, estimada 3.712. GNRa: nenhum. | Desprezível na energia, mas quebra hipóteses (ex.: geração ≥ 0). | Truncar em zero no cálculo de energia (`greatest(x, 0)`), com flag de linha corrigida. |
| <a id="q9"></a>Q9 | **Geração impossível (acima da capacidade).** | Máximo de 5.378 MWmed. 13 linhas acima de 1.000 MWmed em 2 ids. Ex.: Conj. Mundo Novo gera 7,5× a capacidade instalada num instante. | Infla a geração verificada e, portanto, o denominador do % de corte (pouco, dado o volume). | Flag de outlier quando a geração passa de 1,2× a capacidade instalada do id. Linhas com flag saem do denominador e são listadas no relatório de qualidade. |
| <a id="q10"></a>Q10 | **Disponibilidade não serve como teto.** | Geração maior que 105% da disponibilidade em 1,29 mi linhas (9,4%). | Usar a disponibilidade como "geração possível" estaria errado. | Não usar `val_disponibilidade` nos KPIs. A geração possível é geração + GNRa (ver briefing). |
| Q11 | **Limitação, razão e minutos nem sempre andam juntos.** | 10,62 mi linhas sem nada (sem corte) e 3,10 mi com tudo; mas 1.185 linhas têm minutos de restrição sem limite, razão e GNRa, e 1 linha tem limite sem minutos. | Quase nenhum na energia. | "Meia hora com corte" = `val_geracaolimitada` não nulo (que coincide com razão e GNRa não nulas). As 1.185 linhas contam como sem corte. |
| <a id="q12"></a>Q12 | **Mais de 30 minutos numa meia hora.** | 82 linhas com `num_minutos_restricao` > 30 (41 delas em set/2023). | Erro de registro; afeta só análises de duração. | Limitar a 30 minutos nas análises de duração. Não afeta energia. |
| <a id="q13"></a>Q13 | **Uma razão por meia hora, mas minutos de várias razões.** | 56.117 meias horas com 2 ou 3 razões (1,8% das linhas com corte; 1,6 TWh, ou 2,5% da energia cortada). Em 869 há minutos REL, mas a razão registrada é outra. 17 linhas CNF sem minutos CNF. | O corte REL (ressarcível) pode estar levemente subestimado. | Regra principal: toda a GNRa vai para a razão registrada pelo ONS. Na pergunta 4, sensibilidade com a GNRa rateada pelos minutos de cada razão. |
| Q14 | **PAR não aparece.** | O dicionário prevê PAR, mas não há nenhuma linha com essa razão; ENE LOC tem só 9 linhas. | Nenhum. | Manter PAR no mapeamento de razões, para o caso de aparecer. |
| <a id="q15"></a>Q15 | **Referência final fora do REL.** | O dicionário diz que só existe em meias horas REL. Até set/2026 é assim; desde out/2026 aparece também em CNF (30 mil linhas) e ENE (174 mil). | Sinal de mudança na apuração, provavelmente ligada à regulamentação da Lei 15.269/2025. | Não usar a referência final para decidir o que é ressarcível. A classificação usa a razão (glossário) e o cenário ampliado REL + CNF. Ponto levado à equipe regulatória. |
| Q16 | **Detalhe do motivo só a partir de set/2025.** | `dsc_restricao` vazio até ago/2025 e 100% preenchido depois. Texto livre com número de SGI, linha ou transformador. | Não dá para analisar o motivo detalhado antes de set/2025. | Usar só como detalhe no período disponível; agrupar em categorias (ex.: "Controle de frequência do SIN", "Limitação da transmissão na LT...") numa fase seguinte. |
| Q17 | **Referência menor que a geração em meia hora com corte.** | 544.359 linhas com limite e referência < geração. | Nessas meias horas a GNRa é zero: o limite existiu, mas não houve perda estimada. | Nenhum: é a regra do ONS (GNRa nunca negativa). Documentado para não ser confundido com erro. |
| Q18 | **Geração acima do limite.** | 214.186 linhas com geração > limite × 1,05 + 1 MW. | O limite pode valer só parte da meia hora (ver minutos). | Nenhum. Documentado. |
| <a id="q19"></a>Q19 | **Nomes que mudam.** | 2 ids: `CEUCZ` ("Icaraizinho" / "Eol Icaraizinho") e `CJU_PE4ETAT` ("230 kV" / "230kV"). | Rankings por nome dividiriam um mesmo id. | Chave = `id_ons`; nome exibido = o mais recente. |
| Q20 | **Ids que entram e saem.** | 203 ids distintos; 76 entram depois de out/2021 e 50 saem antes de dez/2026 (novos parques e reorganização de conjuntos); 1 id com buraco. | Séries por id começam e terminam em datas diferentes; um conjunto reorganizado vira outro id. | Rankings sobre um período fixo; para séries longas, mapear usinas a conjuntos pelo `usina_conj` na fase de modelagem. |
| Q21 | **Base não é só Nordeste, e subsistema ≠ região.** | Base tem RS, SC e MG; MA está no subsistema Norte. | Filtrar por subsistema NE perderia o MA (0,49 TWh cortados). | Filtro pela **UF**. |
| Q22 | **Principal e detalhamento não batem exatamente.** | Geração difere mais de 1 MW em 833.406 de 13,7 mi pares (6,1%), mas o total difere 0,3% (501,3 × 499,9 TWh). 240 meias horas só no principal. | Pequeno. | `coff` é a fonte de verdade dos KPIs. `coff_det` só para análises por usina e de vento. |
| Q23 | **Vento inválido.** | `flg_dadoventoinvalido = 1` em 15,0 mi linhas (17,8%); 380 linhas com vento acima de 40 m/s. | Análises de vento sem filtro ficariam erradas. | Usar o vento só com os dois flags iguais a 0. |
| Q24 | **Fuso horário não documentado.** | Ver seção 3. | Perfil horário (pergunta 3) poderia ficar deslocado. | Assumir horário de Brasília, com a evidência do perfil horário registrada no notebook. |
| Q25 | **Formatos e schema ao longo do tempo.** | 63 meses, todos com Parquet hoje; nenhum mês com coluna faltando, coluna a mais ou tipo diferente, nos dois conjuntos. | Nenhum hoje. | Pipeline com fallback para CSV e união por nome de coluna; o notebook recompara o schema de cada mês a cada execução. |
| Q26 | **Conjunto sem prefixo `CJU_` e CEG `-`.** | `BACLAX` e `BACLA2X` (Conj. Campo Largo e Campo Largo 2, BA) são conjuntos no cadastro `usina_conjunto`, mas o id não segue o padrão. Nos conjuntos, o CEG vem como `-`. | Pelo prefixo, os dois seriam tratados como usinas e ficariam sem capacidade. | Conjunto = id com prefixo `CJU_` **ou** que aparece como conjunto no cadastro. CEG `-` vira nulo no staging. |
| Q27 | **Uma usina em vários conjuntos.** | 239 das 1.103 usinas eólicas do cadastro aparecem na última composição de mais de um conjunto (o conjunto antigo foi extinto e a usina passou para outro). | Somar a capacidade de todos os ids conta a mesma usina mais de uma vez. | `dim_usina.fl_ativa`: a capacidade total do parque só é somada sobre os ids ativos no fim da base (153 ids, 34,6 GW, o mesmo total do cadastro). |
| Q28 | **Conjunto extinto sem composição.** | `CJU_CESER` (Conj. Serrote, CE) sai da base em mai/2022 e não está no cadastro `usina_conjunto`. | Fica sem capacidade, ano de entrada e modalidade. | Mantido na dimensão com capacidade nula; o teste `not_null` da capacidade é só aviso. Fica fora do cálculo de outliers. |
| Q29 | **Geração acima da capacidade.** | Com a capacidade por id, 1.180 meias horas (0,01%) passam de 1,2 × a capacidade instalada. | Ver Q9. | `fct_cortes_horario.qtd_meias_horas_outlier`; a geração dessas meias horas sai da geração verificada e da possível. A bruta continua em `geracao_verificada_bruta_mwh`. |

## 7. Decisões que saem daqui

1. **Fato principal:** `coff`, filtrado pelas UFs do Nordeste.
2. **Energia cortada (MWh)** = Σ GNRa × 0,5, nas meias horas com `val_geracaolimitada` não nulo.
3. **Geração possível (MWh)** = Σ (geração verificada truncada em zero, sem outliers) × 0,5 + energia cortada.
4. **% de corte** usa só as usinas da base (Tipo I, II-B e II-C).
5. **Potencialmente ressarcível:** GNRa com razão REL (regra atual da ANEEL); cenário ampliado REL + CNF; sensibilidade com rateio por minutos.
6. **Meses parciais** ficam fora das séries e das variações.
7. **Chaves:** `id_ons` para usina ou conjunto; CEG para ligar com cadastros.

## 8. Ordem de grandeza (sanidade, Nordeste)

| Ano | Meses | Geração verificada | Energia cortada (GNRa) | % de corte |
| --- | --- | --- | --- | --- |
| 2021 | 3 | 16,3 TWh | 0,03 TWh | 0,2% |
| 2022 | 12 | 71,3 TWh | 0,4 TWh | 0,6% |
| 2023 | 12 | 85,7 TWh | 3,4 TWh | 3,8% |
| 2024 | 12 | 96,5 TWh | 9,5 TWh | 8,9% |
| 2025 | 12 | 104,6 TWh | 25,9 TWh | 19,9% |
| 2026 | 12 (dez parcial) | 95,6 TWh | 23,8 TWh | 20,0% |

Valores preliminares, antes dos tratamentos acima. Servem só para mostrar que os números têm ordem de grandeza plausível. As respostas às perguntas vêm na fase de análise.

## 9. Modelo estrela

Construído pelo dbt em `pipeline/dbt` sobre o BigQuery. Pensado para o Power BI: um fato e três dimensões,
todas ligadas por chaves simples.

```
             dim_tempo (id_tempo)
                    │
dim_usina ── fct_cortes_horario ── dim_motivo
(id_usina)                          (cod_motivo)
```

| Tabela | Grão | Linhas | Destaques |
| --- | --- | --- | --- |
| `fct_cortes_horario` | usina (ou conjunto) × hora × motivo | 7,04 mi | Energia cortada (GNRa e efetiva), geração verificada, de referência e possível, minutos de restrição, rateio por minutos. Clustering por `id_estado` e `id_usina`. |
| `dim_usina` | id do ONS | 203 | Estado, região, `fl_nordeste`, tipo de id (usina ou conjunto), modalidade, capacidade (MW), quantidade de usinas, ano de entrada em operação, `fl_ativa`. |
| `dim_tempo` | hora | 46.032 | Data, hora, mês, ano, trimestre, dia da semana, feriado nacional, dia útil, estação (seca/chuvosa), safra dos ventos, faixa horária, `fl_mes_completo`. |
| `dim_motivo` | razão do corte | 5 | REL, CNF, ENE, PAR e SEM (sem corte), com `fl_ressarcivel` (só REL) e `fl_ressarcivel_cenario_ampliado` (REL e CNF). |

**Por que o motivo faz parte do grão do fato.** A fonte é meia-horária e cada meia hora tem uma razão. Uma hora
pode ter uma meia hora REL e outra CNF; somar as duas numa linha só obrigaria a escolher um motivo. Com o motivo
no grão, nenhuma energia muda de classificação. 'SEM' marca as meias horas sem corte, que carregam a geração
verificada (denominador do % de corte).

**Colunas de medida do fato (MWh):**

| Coluna | Definição |
| --- | --- |
| `energia_cortada_mwh` | GNRa × 0,5 nas meias horas com limite. Regra do ONS; é a medida principal. |
| `energia_cortada_efetiva_mwh` | GNRa só quando a usina ficou presa no limite (≤ 5% ou 5 MW). Comparável com os levantamentos publicados até meados de 2025 (seção 10). |
| `geracao_verificada_mwh` | Geração verificada, negativos truncados em zero e outliers (Q29) excluídos. |
| `geracao_referencia_mwh` | Geração de referência do ONS (o que a usina geraria sem o corte). |
| `geracao_possivel_mwh` | `geracao_verificada_mwh` + `energia_cortada_mwh`. Denominador do % de corte. |
| `energia_cortada_{rel,cnf,ene}_rateio_mwh` | Sensibilidade de Q13: GNRa dividida pelos minutos de cada razão. |

**Decisões e simplificações da modelagem:**

- **Estação seca e chuvosa** segue o período hidrológico do SIN: chuvosa de novembro a abril, seca de maio a
  outubro. É uma simplificação: o regime de chuvas varia dentro do Nordeste (o litoral leste chove de abril a julho).
  A **safra dos ventos** (julho a novembro) tem flag própria, porque é ela que explica os picos de corte.
- **Dia útil** exclui fins de semana, feriados nacionais e os pontos facultativos nacionais de Carnaval e
  Corpus Christi. Feriados estaduais e municipais ficam de fora.
- **Capacidade e ano de entrada** vêm do cadastro de capacidade (unidades em operação comercial), ligado pelo
  CEG. Para conjuntos, soma a composição vigente ou a última composição registrada (Q26 a Q28). É uma foto de
  hoje: a capacidade de anos anteriores não é reconstruída.
- **Atributos da usina** (nome, estado, agente, ponto de conexão) são os do registro mais recente (Q19).

## 10. Conferência com números publicados

Detalhes e gráfico em [`analysis/notebooks/02_conferencia.ipynb`](../analysis/notebooks/02_conferencia.ipynb).
Os números publicados somam eólicas e solares, então a conferência soma o conjunto solar do ONS
(`restricao_coff_fotovoltaica_tm`) com a mesma regra.

| Recorte | Publicado | Calculado: GNRa | Calculado: efetiva | Diferença (medida comparável) | Fonte |
| --- | --- | --- | --- | --- | --- |
| Brasil, out/2021 a set/2025 | 35,14 TWh | 41,86 TWh | 34,69 TWh | −1,3% | [ePowerBay](https://www.epowerbay.com/single-post/constrained-off-cortes-na-geracao-renovavel-batem-recorde-em-setembro-de-2025), [Arandanet](https://www.arandanet.com.br/revista/em/noticia/11749-Cortes-em-usinas-eolicas-e-solares-somam-35-milhoes-de-MWh.html) |
| RN, out/2021 a set/2025 | 12,52 TWh | 14,41 TWh | 12,58 TWh | +0,5% | [Desenvolvimento em Perspectiva](https://desenvolvimentoemperspectiva.substack.com/p/uma-luz-para-o-ressarcimento-do-curtailment) |
| BA, out/2021 a set/2025 | 10,38 TWh | 12,37 TWh | 9,79 TWh | −5,7% | idem |
| Brasil, set/2025 | cerca de 4,6 TWh | 5,08 TWh | 4,39 TWh | −4,6% | [ePowerBay](https://www.epowerbay.com/single-post/constrained-off-cortes-na-geracao-renovavel-batem-recorde-em-setembro-de-2025) |
| Brasil, ago/2025 | 4,1 TWh | 4,53 TWh | 3,88 TWh | −5,3% | [Diário do Nordeste](https://diariodonordeste.verdesmares.com.br/negocios/ceara-perde-energia-suficiente-para-abastecer-16-milhoes-de-casas-entenda-o-curtailment-1.3697888) |
| Brasil, ago/2025 | 3,65 TWh | 4,53 TWh | 3,88 TWh | +6,4% | [Gerawatts](https://www.gerawatts.com.br/nivel-de-curtailment-sobe-36-em-agosto/) |
| RN, 2026 até 23/nov | 12,09 TWh | 11,53 TWh | 10,45 TWh | −4,6% (GNRa) | BrazilGrid, via [Agora RN](https://agorarn.com.br/politica/prates-governo-lula-fontes-renovaveis/) |
| BA, 2026 até 23/nov | 9,21 TWh | 9,04 TWh | 7,39 TWh | −1,9% (GNRa) | idem |

**Explicação das diferenças:**

1. **Critério de corte efetivo.** A GNRa de todas as meias horas com limite fica 19% acima do acumulado
   publicado. Os levantamentos contam só as meias horas em que a usina ficou presa no limite (5% ou 5 MW); com
   esse critério, o acumulado nacional fica a 1,3%.
2. **Mudança na apuração do ONS a partir de ago/2025.** Segundo a ePowerBay, a Geração de Referência Final
   passou a contar o corte mesmo fora do critério. Os números de 2026 confirmam: ficam perto da GNRa bruta
   (−2% a −5%) e longe da efetiva. Agosto de 2025, mês da transição, tem fontes divergentes (3,65 e 4,1 TWh), e
   o calculado fica entre as duas.
3. **Revisões e safra dos dados.** O ONS revisa o passado, e as matérias usaram os dados disponíveis na época.
4. **Sem explicação completa:** a Bahia no acumulado (−5,7%) e os números de 2026 da BrazilGrid, 2% a 5% acima
   da GNRa. As metodologias não foram publicadas em detalhe.

**Conclusão:** com a medida comparável de cada período, os totais ficam entre −5,7% e +6,4% dos números
publicados, e o acumulado nacional, que é o número mais citado, fica a 1,3%. O fato guarda as duas medidas para
que o dashboard deixe claro qual está em uso.

**Conferência do BigQuery.** O teste `fct_reconcilia_com_staging` garante que o fato soma o staging. A consulta
[`analysis/sql/conferencia_mensal.sql`](../analysis/sql/conferencia_mensal.sql) dá o total mensal eólico no
BigQuery, que tem que bater com a última tabela do notebook (mesmos Parquet). Antes da primeira carga, os
modelos foram executados localmente, traduzidos para DuckDB, e reproduziram os totais acima.

