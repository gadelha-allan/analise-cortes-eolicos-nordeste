# Glossário: cortes de geração eólica

> Este glossário explica o negócio por trás dos dados: o que é um corte, quem decide, quem pode ser cortado e o que pode ser ressarcido.
> As colunas da base estão no [dicionário de dados](dicionario.md). O problema e as perguntas estão no [briefing](briefing.md).

## Em 2 minutos

1. **O que é um corte.** Venta, a usina eólica está pronta para gerar, mas o **ONS** manda reduzir a produção. Essa redução imposta por fatores externos à usina é o ***constrained-off*** (ou *curtailment*). A energia que deixou de ser gerada é a **geração frustrada**.
2. **Quem decide.** O ONS, em **tempo real**, a partir da sala de controle. Ele envia um limite de geração (em MW) para a usina ou para o conjunto de usinas.
3. **Quem pode ser cortado.** Só as usinas que o ONS despacha: **Tipo I, Tipo II-B e Tipo II-C**. Usinas **Tipo III** não têm relacionamento operacional com o ONS e não aparecem na base. Por isso, o **% de corte** usa como denominador apenas a geração possível das usinas da base.
4. **Por que se corta.** Há quatro razões: **REL** (falha ou indisponibilidade de equipamentos externos à usina, como linhas e subestações), **CNF** (confiabilidade, ou seja, segurança elétrica da rede), **ENE** (razão energética: há mais oferta do que consumo) e **PAR** (restrição prevista no parecer de acesso da usina).
5. **O que é ressarcível.** Pela regra da ANEEL (REN 1.030/2022, alterada pela REN 1.073/2023), só o corte por **REL** gera ressarcimento, e apenas acima de uma **franquia anual de horas**. O pagamento sai do **ESS** (Encargos de Serviços do Sistema) e é calculado pela **CCEE**. Essa regra está em disputa (ver [Ressarcimento](#ressarcimento)).
6. **Como os dados mostram isso.** Cada linha é uma **usina ou conjunto de usinas** numa **meia hora**. Os valores estão em **MWmed** (potência média na meia hora). O corte da meia hora é a **GNRa**: o quanto a usina poderia gerar (geração de referência) menos o que gerou, quando houve limitação. Para virar energia, multiplica-se por **0,5 h**.

---

## Atores

| Termo | O que é |
| --- | --- |
| **ONS** (Operador Nacional do Sistema Elétrico) | Coordena e controla a operação das usinas e da transmissão do Sistema Interligado Nacional (SIN). É quem ordena os cortes. Publica os dados usados neste projeto. |
| **ANEEL** (Agência Nacional de Energia Elétrica) | Agência reguladora. Define, por resolução normativa, quais cortes dão direito a ressarcimento. |
| **CCEE** (Câmara de Comercialização de Energia Elétrica) | Faz a contabilização do mercado. Calcula a geração frustrada ressarcível e o valor do ressarcimento via ESS. |
| **MME** (Ministério de Minas e Energia) | Formula a política do setor. Participa da discussão sobre as regras de ressarcimento. |
| **Agente operador** | Empresa responsável pela operação da usina ou do conjunto de usinas (`nom_agenteoperador`). |
| **SIN** (Sistema Interligado Nacional) | A rede elétrica interligada do Brasil, dividida em quatro subsistemas: Sudeste/Centro-Oeste, Sul, Nordeste e Norte. |

## O corte

| Termo | O que é |
| --- | --- |
| ***Constrained-off*** | Redução da geração de uma usina, ordenada pelo ONS, por motivos externos à usina. Também chamado de *curtailment* ou **corte de geração**. |
| ***Constrained-on*** | O contrário: o ONS manda uma usina gerar **mais** do que ela geraria pela ordem de mérito. Não é objeto deste projeto. |
| **Geração limitada** | O limite de potência que o ONS impõe à usina em tempo real (`val_geracaolimitada`). Se for zero, a usina teve de ficar desligada. Se for nulo, não houve limitação naquela meia hora. |
| **Geração verificada** | O que a usina de fato gerou, medido pelo sistema de supervisão do ONS (SCADA) e ajustável pelo agente depois da operação (`val_geracao`). |
| **Geração de referência** | Estimativa de quanto a usina poderia ter gerado se não houvesse limitação (`val_geracaoreferencia`). É calculada pelo ONS a partir do vento medido e da curva da usina, conforme a rotina operacional RO-AO.BR.13. |
| **Geração de referência final** | A geração de referência depois das regras de apuração, calculada apenas nas meias horas com restrição por REL. É o valor que o ONS envia à CCEE para o ressarcimento (`val_geracaoreferenciafinal`). |
| **GNRa** (Geração Não Realizada Apurada) | Estimativa da geração frustrada na meia hora: geração de referência menos geração verificada, nunca negativa, apenas nas meias horas com limitação (`val_geracaonaorealizadaapurada`). É a base do KPI **energia cortada**. |
| **Geração frustrada** | Nome genérico da energia que deixou de ser gerada por causa do corte. |
| **Disponibilidade** | Potência que a usina tinha disponível, considerando máquinas paradas para manutenção ou com falha (`val_disponibilidade`). |

## Razões do corte

O ONS classifica cada restrição por **razão** (`cod_razaorestricao`) e **origem** (`cod_origemrestricao`).

| Código | Razão | Exemplo | Ressarcível pela REN 1.030/2022? |
| --- | --- | --- | --- |
| **REL** | **Indisponibilidade externa (elétrica).** Um equipamento fora da usina (linha de transmissão, transformador, subestação) está desligado ou com defeito, e a energia não tem por onde sair. | Uma linha de transmissão desliga e o parque perde o caminho para escoar a energia. | **Sim**, acima da franquia anual. |
| **CNF** | **Confiabilidade.** A rede está inteira, mas gerar tudo poria em risco a segurança elétrica (estabilidade, sobrecarga em contingência). | O ONS limita a geração de uma região para que, se uma linha cair, as outras não fiquem sobrecarregadas. | Não pela regra de 2022/2023. A Lei 15.269/2025 trata do tema e está em regulamentação. |
| **ENE** | **Razão energética.** Há mais energia disponível do que consumo, e o ONS precisa reduzir geração para equilibrar o sistema. | Domingo ao meio-dia: muita geração solar e eólica e pouco consumo. | Não. |
| **PAR** | **Parecer de acesso.** A restrição já estava prevista no documento que autorizou a conexão da usina à rede. | A usina aceitou se conectar sabendo que haveria limitação até uma obra de reforço ficar pronta. | Não. |

| Código | Origem |
| --- | --- |
| **LOC** | **Local**: a restrição afeta uma área específica da rede. |
| **SIS** | **Sistêmica**: a restrição vem de uma condição do sistema como um todo. |

## Tipos de usina: modalidade de operação

O ONS classifica as usinas em **modalidades de operação** (Procedimentos de Rede, Submódulo 26.2). A modalidade define o quanto o ONS controla a usina e, portanto, **se ela pode ser cortada**.

| Modalidade | O que significa | Pode ser cortada pelo ONS? |
| --- | --- | --- |
| **Tipo I** | Programação e despacho **centralizados**: o ONS programa e controla a geração em tempo real. Inclui usinas conectadas à Rede Básica que afetam a operação ou com potência acima de 30 MW. | Sim |
| **Tipo II-A** | Usinas térmicas não classificadas como Tipo I, com custo variável unitário. | Não se aplica às eólicas |
| **Tipo II-B** | Usinas que precisam enviar informações ao ONS e cuja operação afeta o sistema, sem despacho centralizado de rotina. | Sim |
| **Tipo II-C** | Usinas agrupadas num **conjunto de usinas**, que o ONS controla como um bloco no ponto de conexão comum. É a modalidade da grande maioria das eólicas. | Sim |
| **Tipo III** | Usinas sem relacionamento operacional com o ONS. Em geral pequenas e conectadas à rede de distribuição. Cortes nelas dependem da distribuidora. | **Não** |

**Consequência para a análise:** a base de *constrained-off* do ONS só contém usinas e conjuntos Tipo I, II-B e II-C (confirmado no [perfilamento](../analysis/notebooks/01_perfilamento.ipynb)). O **% de corte** de um estado usa como denominador a geração possível **dessas** usinas. Usar toda a geração eólica do estado diluiria o percentual com usinas que nunca podem ser cortadas pelo ONS.

## Conjuntos de usinas

| Termo | O que é |
| --- | --- |
| **Conjunto de usinas** | Grupo de usinas (em geral Tipo II-C) que compartilham o ponto de conexão com a rede. O ONS envia **um** limite para o conjunto, e não para cada usina. Os identificadores começam com `CJU_` e não têm CEG. |
| **Ponto de conexão** | Subestação onde a usina ou conjunto se liga à rede (`id_pontoconexao`, `nom_pontoconexao`). |
| **CEG** | Código Único do Empreendimento de Geração, definido pela ANEEL. Identifica a usina no cadastro da agência. Conjuntos não têm CEG (aparecem como `-`). |
| **`id_ons`** | Identificador da usina ou do conjunto no ONS. É a **chave** usada no projeto, porque nomes mudam com o tempo. |

**Consequência para a análise:** o corte e a razão do corte são registrados **por conjunto**. A análise "por usina" da pergunta 2 é, na maioria dos casos, uma análise **por conjunto de usinas**. O detalhamento por usina tem geração e vento por usina, mas não tem a razão do corte.

## Ressarcimento

| Termo | O que é |
| --- | --- |
| **REN ANEEL 1.030/2022** | Resolução Normativa que consolidou as regras de *constrained-off* para eólicas. Limita o ressarcimento às restrições por **indisponibilidade externa** (REL). |
| **REN ANEEL 1.073/2023** | Alterou a REN 1.030/2022, reescrevendo as regras de *constrained-off* de eólicas e estendendo regras às solares. |
| **Franquia de horas** | Quantidade de horas de corte por REL, a cada ano civil, que **não** é ressarcida. O ressarcimento só vale para o que passar da franquia. Material jurídico consultado cita 78 horas por ano para eólicas, valor a confirmar no texto da resolução. |
| **ESS** (Encargos de Serviços do Sistema) | Encargo pago pelos consumidores que cobre custos de operação do sistema, inclusive o ressarcimento de *constrained-off*. |
| **Corte potencialmente ressarcível** | Neste projeto: energia cortada (GNRa) nas meias horas com razão **REL**, **antes** da franquia. É um teto, não o valor que será pago. |

**Situação regulatória (risco para a pergunta 4):**

- Geradores contestaram na Justiça a limitação do ressarcimento ao REL. Houve decisões favoráveis ao ressarcimento integral no TRF1, suspensas pelo STJ a pedido da ANEEL.
- A **Lei 15.269/2025** tratou do ressarcimento de cortes por confiabilidade. Em janeiro de 2026, a ANEEL suspendeu por 90 dias os ressarcimentos de eólicas e solares até regulamentar a lei (Consulta Pública 210).
- Por isso o projeto calcula a pergunta 4 em dois cenários: **regra atual da ANEEL** (só REL, REN 1.030/2022 com as alterações da REN 1.073/2023) e **cenário ampliado** (REL + CNF). A equipe regulatória deve confirmar qual regra vale em cada período.

## Unidades

| Unidade | O que é | Como aparece |
| --- | --- | --- |
| **MW** (megawatt) | Potência: a "velocidade" com que a energia é produzida num instante. | Capacidade instalada. |
| **MWmed** (megawatt médio) | Potência média ao longo de um intervalo. Todos os valores de geração da base estão em MWmed por meia hora. | `val_geracao`, `val_geracaoreferencia`, GNRa etc. |
| **MWh** (megawatt-hora) | Energia: potência × tempo. **1 MWmed durante meia hora = 0,5 MWh.** | KPIs de energia cortada e geração. |
| **GWh / TWh** | 1 GWh = 1.000 MWh. 1 TWh = 1.000.000 MWh. | Totais mensais e anuais. |
| **Patamar semi-horário** | Intervalo de 30 minutos. É o grão de tempo da base. `din_instante` marca o **início** da meia hora. | `din_instante` |

## Geografia

| Termo | O que é |
| --- | --- |
| **Nordeste (região)** | Os nove estados: MA, PI, CE, RN, PB, PE, AL, SE e BA. É o recorte deste projeto. |
| **Subsistema Nordeste** | Divisão **elétrica** do SIN. **Não é igual à região**: o Maranhão pertence ao subsistema **Norte**. O projeto filtra pela sigla do estado, não pelo subsistema. |

## Fontes

- ONS, dicionários de dados dos conjuntos `restricao_coff_eolica_tm`, `restricao_coff_eolica_detail_tm`, `modalidade_usina`, `usina_conjunto` e `capacidade-geracao`, no [bucket público do ONS na AWS](https://ons-aws-prod-opendata.s3.amazonaws.com/). Fonte das definições de colunas, razões (REL, CNF, ENE, PAR) e origens (LOC, SIS).
- ONS, [Procedimentos de Rede, Submódulo 26.2: critérios para classificação da modalidade de operação de usinas](https://www.ons.org.br//ProcedimentosDeRede/M%C3%B3dulo%2026/Subm%C3%B3dulo%2026.2/Subm%C3%B3dulo%2026.2%202020.01.pdf) e [página sobre modalidade de operação](https://www.ons.org.br/paginas/sobre-o-sin/integracao-de-novas-instalacoes/modalidade-de-opera%C3%A7%C3%A3o).
- Canal Solar, [panorama dos cortes de geração renovável](https://canalsolar.com.br/corte-renovavel-panorama-curtailment/): corte só em usinas com despacho centralizado (Tipo I, II-B e II-C).
- UFSC, TCC [*Constrained-off de Usinas Eólicas: análise preliminar da Consulta Pública 022/2022 da ANEEL*](https://repositorio.ufsc.br/handle/123456789/248747) (Engenharia de Energia, Araranguá, 2023): apenas restrições por indisponibilidade de instalações externas geram ressarcimento.
- UFSC, TCC [*Análise dos Impactos da Operacionalização da Redução de Geração por Constrained-off de Usinas Eólicas: Geração frustrada*](https://repositorio.ufsc.br/handle/123456789/242873).
- ANEEL, [Regras para constrained-off de usinas eólicas são aprimoradas](https://www.gov.br/aneel/pt-br/assuntos/noticias/2024/regras-para-constrained-off-de-usinas-eolioeletricas-sao-aprimoradas) (2024).
- Demarest Advogados, [A modernização do marco regulatório do setor elétrico: Lei nº 15.269/2025](https://www.demarest.com.br/wp-content/uploads/2026/01/DEMAREST-A-Modernizacao-do-Marco-Regulatorio-do-Setor-EletricoV7_.pdf): franquia anual de horas.
- pv magazine Brasil, [ANEEL determina suspensão do ressarcimento por cortes de geração para solares e eólicas por 90 dias](https://www.pv-magazine-brasil.com/2026/01/20/aneel-determina-suspensao-do-ressarcimento-por-cortes-de-geracao-para-solares-e-eolicas-por-90-dias/) (jan/2026).
- Lex, [STJ suspende decisões que obrigavam ressarcimento integral de cortes de geração](https://www.lex.com.br/stj-suspende-decisoes-que-obrigavam-ressarcimento-integral-de-cortes-de-geracao-de-energia-eolica-e-solar/).
