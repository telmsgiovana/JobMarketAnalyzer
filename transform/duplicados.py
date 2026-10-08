"""Marca as vagas repetidas, sem apagar nenhuma.

A mesma vaga entra no banco mais do que uma vez por dois motivos:

- **republicacao**: o anuncio expira no portal, a empresa volta a publicar e o
  portal atribui um id novo. As duas linhas nao coexistem — a primeira para de
  ser vista quando a segunda aparece.
- **anuncio repetido**: a empresa publica duas vezes no mesmo dia, com ids
  seguidos. As duas ficam vivas.

Nos dois casos nao ha como ter a certeza so pelo titulo: uma empresa pode mesmo
precisar de duas pessoas para a mesma funcao. A prova usada aqui e a descricao:
dois anuncios com o texto caracter a caracter igual sao o mesmo anuncio.

Dai os quatro estados gravados em estado_duplicado:

    unica           nao tem par
    principal       tem copias provadas, e e a que fica (a mais recente)
    duplicada       copia provada de outra linha — e a unica que se exclui
    indeterminada   tem par pelo titulo, mas falta a descricao para provar

Para contar vagas sem repetidos:  WHERE estado_duplicado <> 'duplicada'

Roda com:  python -m transform.duplicados
"""

from database.db import conectar

# As tres janelas sobre o mesmo grupo (empresa + titulo + local):
#
#   n_frouxo   quantas linhas tem o grupo
#   n_estrito  quantas linhas tem a mesma descricao
#   posicao    ordem dentro das que tem a mesma descricao, da mais recente
#              para a mais antiga; o desempate pelo rowid garante que ha
#              sempre uma so posicao 1, mesmo com datas iguais
#
# PARTITION BY e um GROUP BY que nao junta as linhas: cada linha continua a
# existir e recebe ao lado o resultado calculado sobre o grupo dela.
CLASSIFICAR = """
WITH grupos AS (
    SELECT rowid AS rid,
           COUNT(*) OVER (PARTITION BY company, title, location_raw) AS n_frouxo,
           COUNT(*) OVER (PARTITION BY company, title, location_raw, description_clean) AS n_estrito,
           ROW_NUMBER() OVER (
               PARTITION BY company, title, location_raw, description_clean
               ORDER BY first_seen DESC, rowid DESC
           ) AS posicao,
           description_clean IS NOT NULL AS tem_descricao
    FROM vagas
)
UPDATE vagas SET estado_duplicado = CASE
    WHEN grupos.n_estrito > 1 AND grupos.tem_descricao
        THEN CASE WHEN grupos.posicao = 1 THEN 'principal' ELSE 'duplicada' END
    WHEN grupos.n_frouxo > 1 THEN 'indeterminada'
    ELSE 'unica'
END
FROM grupos WHERE vagas.rowid = grupos.rid
"""


def marcar_duplicados(conn):
    """Reclassifica a tabela inteira.

    Ao contrario das outras normalizacoes, esta nao pode ser incremental: uma
    vaga que hoje e unica passa a ter copia amanha. Como corre toda dentro do
    banco, sem texto a viajar pela rede, refazer tudo e barato.
    """
    conn.execute(CLASSIFICAR)
    conn.commit()

    return conn.execute("""
        SELECT estado_duplicado, COUNT(*) FROM vagas GROUP BY 1 ORDER BY 2 DESC
    """).fetchall()


if __name__ == "__main__":
    conn = conectar()
    for estado, quantas in marcar_duplicados(conn):
        print(f"{estado:<15} {quantas}")
    conn.close()
