from database.db import conectar

workplace={"Híbrido":"hibrido",
            "Híbrido/Flexible":"hibrido",
            "Presencial":"presencial",
            "Remoto":"remoto",
            "hybrid":"hibrido",
            "on-site":"presencial",
            "onsite":"presencial",
            "remote":"remoto",
            "unspecified":"desconhecido"}

def normalizar():
    conn=conectar()
    for sujo,limpo in workplace.items():
        conn.execute(
            "UPDATE vagas SET workplace_type_normalized=? where workplace_type=?",
            (limpo,sujo),
        )

    conn.execute(
        "UPDATE vagas SET workplace_type_normalized=? where workplace_type is NULL",
        ("desconhecido",),
    )

    conn.commit()
    conn.close()


if __name__ == "__main__":
    normalizar()
   
    

