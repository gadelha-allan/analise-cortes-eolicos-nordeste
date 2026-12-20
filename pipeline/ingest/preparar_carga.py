"""Valida os arquivos baixados do ONS e grava Parquet padronizado para o BigQuery.

Entrada: data/raw/<conjunto>/ (gerado por baixar_ons.py)
Saída:   data/staged/<tabela>/*.parquet e data/staged/relatorio_validacao.json

Para cada mês da restrição eólica:
- lê o Parquet ou, se não houver, o CSV (separador ';');
- confere se todas as colunas esperadas existem e converte para um schema fixo;
- aplica as regras de validação abaixo.

Erros interrompem a carga (código de saída 1). Avisos só vão para o relatório.

Uso:
    python pipeline/ingest/preparar_carga.py
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parents[2]
RAW = RAIZ / "data" / "raw"
STAGED = RAIZ / "data" / "staged"

# Schema padronizado da restrição eólica (coluna -> tipo DuckDB)
SCHEMA_COFF = {
    "id_subsistema": "VARCHAR",
    "nom_subsistema": "VARCHAR",
    "id_estado": "VARCHAR",
    "nom_estado": "VARCHAR",
    "nom_usina": "VARCHAR",
    "id_ons": "VARCHAR",
    "ceg": "VARCHAR",
    "din_instante": "TIMESTAMP",
    "val_geracao": "DOUBLE",
    "val_geracaolimitada": "DOUBLE",
    "val_disponibilidade": "DOUBLE",
    "val_geracaoreferencia": "DOUBLE",
    "val_geracaoreferenciafinal": "DOUBLE",
    "cod_razaorestricao": "VARCHAR",
    "cod_origemrestricao": "VARCHAR",
    "dsc_restricao": "VARCHAR",
    "id_pontoconexao": "VARCHAR",
    "nom_pontoconexao": "VARCHAR",
    "nom_agenteoperador": "VARCHAR",
    "val_geracaonaorealizadaapurada": "DOUBLE",
    "num_minutos_rel": "BIGINT",
    "num_minutos_cnf": "BIGINT",
    "num_minutos_ene": "BIGINT",
    "num_minutos_restricao": "BIGINT",
}

# Cadastros: tabela no BigQuery -> (conjunto no bucket, colunas obrigatórias)
CADASTROS = {
    "usina_conjunto": ("usina_conjunto", ["id_ons_conjunto", "id_ons_usina", "ceg", "id_tipousina", "dat_fimrelacionamento"]),
    "capacidade_geracao": ("capacidade-geracao", ["ceg", "nom_tipousina", "val_potenciaefetiva", "dat_entradaoperacao", "dat_desativacao"]),
}

RAZOES_VALIDAS = ("REL", "CNF", "ENE", "PAR")
PADRAO_MES = re.compile(r"_(\d{4})_(\d{2})\.(parquet|csv)$", re.IGNORECASE)


class Relatorio:
    def __init__(self) -> None:
        self.erros: list[str] = []
        self.avisos: list[str] = []
        self.resumo: dict = {}

    def erro(self, msg: str) -> None:
        print(f"ERRO   {msg}")
        self.erros.append(msg)

    def aviso(self, msg: str) -> None:
        print(f"AVISO  {msg}")
        self.avisos.append(msg)


def leitor(arquivo: Path) -> str:
    if arquivo.suffix.lower() == ".parquet":
        return f"read_parquet('{arquivo}')"
    return f"read_csv('{arquivo}', delim = ';', header = true, all_varchar = true)"


def arquivos_mensais(conjunto: str) -> dict[str, Path]:
    """Um arquivo por competência, preferindo Parquet."""
    escolhidos: dict[str, Path] = {}
    for p in sorted((RAW / conjunto).glob("*")):
        m = PADRAO_MES.search(p.name)
        if not m:
            continue
        mes = f"{m[1]}-{m[2]}"
        if mes not in escolhidos or p.suffix.lower() == ".parquet":
            escolhidos[mes] = p
    return escolhidos


def preparar_coff(con: duckdb.DuckDBPyConnection, rel: Relatorio) -> None:
    conjunto = "restricao_coff_eolica_tm"
    meses = arquivos_mensais(conjunto)
    if not meses:
        rel.erro(f"{conjunto}: nenhum arquivo encontrado em {RAW / conjunto}")
        return

    # Sequência de meses sem buracos
    periodos = sorted(meses)
    primeiro, ultimo = periodos[0], periodos[-1]
    esperado = []
    ano, mes = map(int, primeiro.split("-"))
    while f"{ano:04d}-{mes:02d}" <= ultimo:
        esperado.append(f"{ano:04d}-{mes:02d}")
        ano, mes = (ano + 1, 1) if mes == 12 else (ano, mes + 1)
    faltando = sorted(set(esperado) - set(periodos))
    if faltando:
        rel.erro(f"{conjunto}: meses faltando na sequência: {faltando}")

    selects_por_ano: dict[str, list[str]] = {}
    total_linhas = 0
    for competencia, arquivo in meses.items():
        colunas = set(con.sql(f"describe select * from {leitor(arquivo)}").df()["column_name"])
        ausentes = sorted(set(SCHEMA_COFF) - colunas)
        extras = sorted(colunas - set(SCHEMA_COFF))
        if ausentes:
            rel.erro(f"{competencia}: colunas ausentes {ausentes} em {arquivo.name}")
            continue
        if extras:
            rel.aviso(f"{competencia}: colunas novas ignoradas {extras} em {arquivo.name}")

        conversoes = ", ".join(f"try_cast({c} as {t}) as {c}" for c, t in SCHEMA_COFF.items())
        select = (
            f"select {conversoes}, '{competencia}' as competencia, '{arquivo.name}' as arquivo_origem "
            f"from {leitor(arquivo)}"
        )
        con.sql(f"create or replace temp view mes as {select}")

        n, chaves_repetidas, fora_do_mes, fora_da_meia_hora, chave_nula, gnra_negativa, razao_invalida, conversao_falhou = con.sql(f"""
            select
              count(*),
              count(*) - count(distinct (id_ons, din_instante)),
              count(*) filter (where strftime(din_instante, '%Y-%m') <> '{competencia}'),
              count(*) filter (where minute(din_instante) not in (0, 30) or second(din_instante) <> 0),
              count(*) filter (where id_ons is null or din_instante is null),
              count(*) filter (where val_geracaonaorealizadaapurada < 0),
              count(*) filter (where cod_razaorestricao is not null and trim(cod_razaorestricao) not in {RAZOES_VALIDAS}),
              count(*) filter (where val_geracao is null)
            from mes
        """).fetchall()[0]
        total_linhas += n

        if n == 0:
            rel.erro(f"{competencia}: arquivo vazio")
        for qtd, descricao in [
            (chaves_repetidas, "chaves (id_ons, din_instante) repetidas"),
            (fora_do_mes, "instantes fora do mês do arquivo"),
            (fora_da_meia_hora, "instantes fora de :00/:30"),
            (chave_nula, "chaves nulas"),
            (gnra_negativa, "GNRa negativa"),
            (razao_invalida, "razões de restrição fora de REL/CNF/ENE/PAR"),
        ]:
            if qtd:
                rel.erro(f"{competencia}: {qtd} linhas com {descricao}")
        if conversao_falhou:
            rel.aviso(f"{competencia}: {conversao_falhou} linhas sem geração verificada (nula ou não numérica)")

        gnra_divergente, geracao_negativa = con.sql("""
            select
              count(*) filter (where val_geracaolimitada is not null
                and abs(val_geracaonaorealizadaapurada - greatest(val_geracaoreferencia - val_geracao, 0)) > 0.01),
              count(*) filter (where val_geracao < 0)
            from mes
        """).fetchall()[0]
        if gnra_divergente:
            rel.aviso(f"{competencia}: {gnra_divergente} linhas com GNRa diferente de max(referência - geração, 0)")
        if geracao_negativa:
            rel.aviso(f"{competencia}: {geracao_negativa} linhas com geração negativa")

        selects_por_ano.setdefault(competencia[:4], []).append(select)

    destino = STAGED / "coff_eolica"
    destino.mkdir(parents=True, exist_ok=True)
    carregado_em = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    for ano, selects in sorted(selects_por_ano.items()):
        uniao = " union all ".join(selects)
        con.sql(
            f"copy (select *, timestamp '{carregado_em}' as carregado_em from ({uniao})) "
            f"to '{destino / f'coff_eolica_{ano}.parquet'}' (format parquet, compression zstd)"
        )
    rel.resumo["coff_eolica"] = {"meses": len(meses), "primeiro": primeiro, "ultimo": ultimo, "linhas": total_linhas}
    print(f"coff_eolica: {len(meses)} meses ({primeiro} a {ultimo}), {total_linhas:,} linhas")


def preparar_cadastros(con: duckdb.DuckDBPyConnection, rel: Relatorio) -> None:
    for tabela, (conjunto, obrigatorias) in CADASTROS.items():
        arquivos = sorted((RAW / conjunto).glob("*.parquet")) or sorted((RAW / conjunto).glob("*.csv"))
        if not arquivos:
            rel.erro(f"{tabela}: nenhum arquivo em {RAW / conjunto}")
            continue
        arquivo = arquivos[0]
        colunas = set(con.sql(f"describe select * from {leitor(arquivo)}").df()["column_name"])
        ausentes = sorted(set(obrigatorias) - colunas)
        if ausentes:
            rel.erro(f"{tabela}: colunas ausentes {ausentes}")
            continue
        n = con.sql(f"select count(*) from {leitor(arquivo)}").fetchall()[0][0]
        if n == 0:
            rel.erro(f"{tabela}: arquivo vazio")
            continue
        destino = STAGED / tabela
        destino.mkdir(parents=True, exist_ok=True)
        con.sql(f"copy (select * from {leitor(arquivo)}) to '{destino / f'{tabela}.parquet'}' (format parquet, compression zstd)")
        rel.resumo[tabela] = {"linhas": n}
        print(f"{tabela}: {n:,} linhas")


def main() -> int:
    if STAGED.exists():
        shutil.rmtree(STAGED)
    STAGED.mkdir(parents=True)

    con = duckdb.connect()
    con.sql(f"set memory_limit = '{os.environ.get('DUCKDB_MEMORIA', '1GB')}'")
    con.sql(f"set threads = {int(os.environ.get('DUCKDB_THREADS', '2'))}")
    con.sql(f"set temp_directory = '{RAIZ / 'data' / 'duckdb_tmp'}'")
    con.sql("set preserve_insertion_order = false")

    rel = Relatorio()
    preparar_coff(con, rel)
    preparar_cadastros(con, rel)

    saida = STAGED / "relatorio_validacao.json"
    saida.write_text(
        json.dumps(
            {"gerado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"), "erros": rel.erros, "avisos": rel.avisos, "resumo": rel.resumo},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\n{len(rel.erros)} erros, {len(rel.avisos)} avisos. Relatório: {saida.relative_to(RAIZ)}")
    return 1 if rel.erros else 0


if __name__ == "__main__":
    sys.exit(main())
