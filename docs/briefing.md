# Briefing: cortes de geração eólica no Nordeste

> **Fase 0: Briefing.** Este documento define o problema antes de abrirmos qualquer dado.
> Ele diz para quem é a análise, que decisões ela apoia, que perguntas responde e como cada número será calculado.
> Termos técnicos estão explicados no [glossário](glossario.md), e as colunas da base, no [dicionário de dados](dicionario.md).

---

## 1. O problema em poucas palavras

Uma usina eólica gera energia quando venta. Às vezes venta, a usina está pronta para gerar, mas o **Operador Nacional do Sistema Elétrico (ONS)** manda reduzir a produção.
Os motivos variam: falta capacidade nas linhas de transmissão para escoar a energia, a rede corre risco de instabilidade ou há mais energia disponível no sistema do que consumo.
Essa redução imposta de fora é chamada de **corte de geração** (em inglês, *curtailment*; no setor elétrico brasileiro, ***constrained-off***).

O Nordeste concentra a maior parte dos parques eólicos do Brasil, e é lá que os cortes mais aparecem.
Para quem é dono de um parque, cada MWh cortado é energia que poderia ter sido vendida e não foi.
Em parte dos casos, a regulação prevê **ressarcimento** ao gerador, mas não em todos, e é preciso saber separar um caso do outro.

**Pergunta central:** quanto estamos perdendo com os cortes, onde, quando e por quê? E quanto disso podemos tentar recuperar?

## 2. Cliente da análise

| Item | Descrição |
| --- | --- |
| **Cliente** | Diretoria de Operações de uma empresa geradora de energia eólica com parques no Nordeste (empresa fictícia, usada como cenário). |
| **Patrocinador** | Diretor(a) de Operações, que aprova o escopo e recebe a apresentação final. |
| **Usuários diretos** | Gerentes de operação dos parques, equipe regulatória e equipe de planejamento financeiro. |
| **Formato de entrega** | Painel para acompanhamento contínuo, relatório escrito e apresentação de 5 minutos para a diretoria. |

## 3. Quem decide o quê

| Quem | Decisão | O que precisa da análise |
| --- | --- | --- |
| **Diretoria de Operações** | Quais parques e estados recebem acompanhamento prioritário. | Ranking de cortes por usina e estado, e a concentração (Pareto). |
| **Equipe regulatória** | Onde vale a pena contestar cortes ou pedir ressarcimento ao ONS e à ANEEL. | Volume de cortes por motivo, e quanto é potencialmente ressarcível, por usina e período. |
| **Planejamento financeiro** | Como ajustar as projeções de receita para descontar os cortes esperados. | Percentual de corte por estado e mês, tendência e sazonalidade. |
| **Gerentes de parque** | Como planejar manutenção e operação em torno dos horários e meses mais críticos. | Perfil de cortes por hora do dia e mês do ano. |

## 4. Decisões que a análise apoia

1. **Priorizar quais parques acompanhar.** Concentrar atenção e recursos onde os cortes são maiores ou crescem mais rápido.
2. **Decidir onde contestar cortes.** Separar o corte que a regulação permite ressarcir do que não permite, e direcionar a equipe regulatória para os casos com maior valor em jogo.
3. **Ajustar as projeções de receita.** Trocar uma premissa genérica de perda por um percentual de corte medido por estado e por mês.

## 5. Perguntas principais

Cada pergunta tem uma consulta SQL própria em `analysis/sql/` e alimenta uma página do painel.

### P1. Quanta energia foi cortada por mês, e a tendência está piorando?

- **Por que importa:** mostra o tamanho do problema e se ele está crescendo.
- **Decisão que apoia:** projeção de receita e urgência do tema para a diretoria.
- **Resposta esperada:** série mensal de energia cortada (MWh), com variação mês a mês e ano a ano, e uma leitura clara da tendência.
- **Cuidado:** o vento no Nordeste é sazonal. Comparar um mês com o mês anterior mistura tendência com estação do ano. A comparação ano a ano (mesmo mês do ano anterior) é a mais justa.

### P2. Quais estados e usinas concentram os cortes? (Pareto)

- **Por que importa:** se poucas usinas respondem pela maior parte dos cortes, o esforço pode ser concentrado nelas.
- **Decisão que apoia:** quais parques acompanhar de perto.
- **Resposta esperada:** ranking de estados e usinas por energia cortada, participação de cada um no total e a curva de Pareto (quantas usinas somam 80% dos cortes).

### P3. Em que horas do dia e meses do ano os cortes acontecem?

- **Por que importa:** cortes concentrados em certos horários e meses indicam a causa (por exemplo, sobra de energia nas horas de pouco consumo) e ajudam a planejar a operação.
- **Decisão que apoia:** planejamento de manutenção e da operação dos parques.
- **Resposta esperada:** mapa de calor de hora do dia × mês do ano com a energia cortada.

### P4. Por que os cortes acontecem, e quanto do corte é potencialmente ressarcível?

- **Por que importa:** o motivo do corte define se o gerador pode pedir ressarcimento.
- **Decisão que apoia:** onde a equipe regulatória deve contestar cortes.
- **Resposta esperada:** energia cortada por motivo, e a parcela classificada como potencialmente ressarcível, por usina e período.
- **Cuidado:** a análise indica o que é **potencialmente** ressarcível pela classificação do motivo. O ressarcimento efetivo depende de regras como franquias de horas e da apuração oficial, e precisa ser confirmado pela equipe regulatória.

### P5. Qual o percentual da geração possível que se perde em cada estado?

- **Por que importa:** o volume absoluto favorece estados com muitos parques. O percentual mostra onde o problema é mais grave em relação ao tamanho de cada estado.
- **Decisão que apoia:** premissas de perda nas projeções de receita, por estado.
- **Resposta esperada:** percentual de corte por estado, no período total e por mês.

## 6. KPIs

Os KPIs abaixo serão calculados exatamente assim em todo o projeto: nas consultas SQL, no painel e no relatório.

**Grão base:** um registro por **usina** e **intervalo de tempo**. Os valores de potência vêm em MW médios no intervalo.
Para virar energia, multiplica-se pela duração do intervalo em horas (Δt). A duração exata do intervalo será confirmada na Fase 1 e registrada no [dicionário](dicionario.md).

| KPI | Definição | Fórmula | Unidade |
| --- | --- | --- | --- |
| **Geração verificada** | Energia que a usina de fato gerou. | Σ (geração verificada em MW × Δt) | MWh |
| **Energia cortada** | Energia que a usina deixou de gerar por ordem do ONS: a diferença entre o que poderia gerar (referência) e o que gerou, nos intervalos com restrição. | Σ max(geração de referência − geração verificada, 0) × Δt | MWh |
| **Geração possível** | O que a usina teria gerado sem o corte. | geração verificada + energia cortada | MWh |
| **% de corte** | Fração da geração possível que foi perdida. | energia cortada ÷ geração possível | % |
| **Participação no total** | Quanto um recorte (estado, usina, motivo) representa do corte total no mesmo período. | energia cortada do recorte ÷ energia cortada total | % |
| **Variação mês a mês (MoM)** | Mudança em relação ao mês anterior. | (E<sub>m</sub> − E<sub>m−1</sub>) ÷ E<sub>m−1</sub> | % |
| **Variação ano a ano (YoY)** | Mudança em relação ao mesmo mês do ano anterior. | (E<sub>m</sub> − E<sub>m−12</sub>) ÷ E<sub>m−12</sub> | % |
| **Corte potencialmente ressarcível** | Parte da energia cortada cujo motivo, pela regulação, dá direito a pedir ressarcimento. | Σ energia cortada nos registros com motivo ressarcível | MWh e % do corte |

**Regras de cálculo:**

- **Agregação:** soma-se a energia (MWh) primeiro e só depois se calculam percentuais. Nunca se tira a média de percentuais de usinas diferentes.
- **Valores negativos:** se a geração verificada passar da referência num intervalo, o corte desse intervalo é zero. Não há "corte negativo".
- **Divisão por zero:** quando o denominador é zero (por exemplo, mês sem nenhum corte no ano anterior), a variação fica vazia, não zero nem infinito.
- **Tempo:** os meses seguem o horário de Brasília. Se a base vier em UTC, a conversão é feita no pipeline.

## 7. Escopo

**Dentro do escopo:**

- **Fonte:** dados abertos do ONS sobre restrição de operação por *constrained-off* de usinas eólicas.
- **Geografia:** usinas eólicas nos estados do Nordeste.
- **Período:** do início da série publicada pelo ONS até o mês completo mais recente.
- **Motivos de corte:** todos os motivos registrados na base, classificados entre potencialmente ressarcível e não ressarcível.

**Fora do escopo (por ora):**

- Usinas solares e outras regiões. A estrutura permite incluí-las depois.
- Valor financeiro exato dos cortes. O relatório pode trazer uma estimativa em R$ com preço de referência, mas deixando claro que é uma estimativa.
- Previsão de cortes futuros. A análise é descritiva e diagnóstica.
- Cálculo oficial de ressarcimento, que depende da apuração do ONS e da ANEEL.

## 8. Hipóteses iniciais

Hipóteses para confirmar ou descartar com os dados:

1. Os cortes cresceram nos anos mais recentes, conforme mais parques entraram em operação sem que a transmissão acompanhasse.
2. Poucos estados e poucas usinas concentram a maior parte dos cortes.
3. Os cortes se concentram na temporada de ventos fortes do Nordeste (segundo semestre) e nas horas de menor consumo.
4. A maior parte do corte recente tem motivo energético (sobra de oferta), que em geral não dá direito a ressarcimento.

## 9. Premissas e riscos

| Premissa ou risco | Impacto | Como tratar |
| --- | --- | --- |
| A geração de referência do ONS é uma estimativa, não uma medição. | A energia cortada herda o erro dessa estimativa. | Registrar a limitação no relatório e usar a referência oficial sem ajustes. |
| Intervalos sem dado ou com valores inconsistentes. | Subestima ou distorce o corte em alguns meses. | Medir a completude por usina e mês na Fase 1 e documentar no dicionário. |
| As regras de ressarcimento mudam com a regulação. | A classificação de "ressarcível" pode ficar desatualizada. | Deixar o mapeamento motivo → ressarcível numa tabela separada e fácil de atualizar. |
| Usinas mudam de nome ou de agrupamento ao longo do tempo. | Rankings podem dividir uma mesma usina em duas. | Usar o identificador do ONS como chave e não o nome. |

## 10. Critério de pronto

A Fase 0 está pronta quando:

- [ ] Alguém que não conhece o setor elétrico lê este briefing e entende o problema, quem decide o quê e o que será entregue.
- [ ] Cada pergunta está ligada a uma decisão e a uma resposta esperada.
- [ ] Cada KPI tem fórmula, unidade e regra de cálculo sem ambiguidade.
- [ ] O escopo deixa claro o que fica de fora.
