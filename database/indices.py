"""Cria os indices da tabela vagas.

Um indice e uma estrutura ordenada que o banco mantem ao lado da tabela, com os
valores de uma coluna e a posicao da linha correspondente. Com ele, filtrar por
essa coluna e saltar direto as linhas certas; sem ele, o banco le a tabela
inteira para achar as que interessam.

Isto nao e detalhe de velocidade. O plano gratuito do Turso conta linhas lidas,
e em outubro de 2026 a conta foi bloqueada com 1,4 mil milhoes de leituras numa
tabela de 6332 linhas. A causa foi exatamente esta: filtros sem indice,
repetidos dentro de ciclos.

O preco de um indice e espaco em disco e um pouco mais de trabalho em cada
escrita, porque o banco tem de o manter atualizado. Com ~6 mil linhas e uma
coleta por dia, nao se nota.

Roda com:  python -m database.indices
"""

from database.db import conectar

# Cada indice existe por causa de um WHERE concreto do projeto.
INDICES = {
    # transform/normalizar.py: procura as descricoes por limpar
    "idx_vagas_description_clean": "vagas (description_clean)",

    # scrapers/itjobs_detalhes.py: procura as vagas do itjobs sem descricao.
    # Indice composto: as duas colunas juntas, na ordem em que o WHERE as usa.
    "idx_vagas_source_descricao": "vagas (source, full_description)",

    # analises e dashboard: contar sem os repetidos
    "idx_vagas_estado_duplicado": "vagas (estado_duplicado)",

    # transform/normalizar.py: preenche pais e cidade por valor distinto
    "idx_vagas_location_raw": "vagas (location_raw)",

    # dashboard: filtrar por pais
    "idx_vagas_country": "vagas (country)",

    # dashboard: separar as vagas de dados e IA das outras
    "idx_vagas_cargo": "vagas (cargo_normalizado)",
}


def criar_indices(conn):
    criados = []
    for nome, alvo in INDICES.items():
        conn.execute(f"CREATE INDEX IF NOT EXISTS {nome} ON {alvo}")
        criados.append(nome)
    conn.commit()
    return criados


def listar_indices(conn):
    return conn.execute("""
        SELECT name FROM sqlite_master
        WHERE type = 'index' AND tbl_name = 'vagas' AND name NOT LIKE 'sqlite_%'
        ORDER BY name
    """).fetchall()


if __name__ == "__main__":
    conn = conectar()

    for nome in criar_indices(conn):
        print(f"ok  {nome}")

    print("\nindices na tabela vagas:")
    for (nome,) in listar_indices(conn):
        print(f"  {nome}")

    conn.close()
