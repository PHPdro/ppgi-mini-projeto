import os
import time


def conectar(tentativas: int = 30):
    """Devolve run(consulta, **params) -> lista de dicionarios, usando o Neo4j."""
    from neo4j import GraphDatabase
    driver = GraphDatabase.driver(os.getenv("NEO4J_URI", "bolt://localhost:7687"),
                                  auth=(os.getenv("NEO4J_USER", "neo4j"),
                                        os.getenv("NEO4J_PASSWORD", "senha12345")))
    for i in range(tentativas):
        try:
            driver.verify_connectivity()
            break
        except Exception:
            if i == tentativas - 1:
                raise
            time.sleep(2)

    def run(consulta, **params):
        with driver.session() as sessao:
            return [r.data() for r in sessao.run(consulta, params)]
    return run
