"""Gera grafo/grafo.cypher: carga + regras do reasoner, para rodar direto no Neo4j."""
import json
import re
from converter import RAIZ, carregar
from regras import REGRAS, regras_hierarquia


def literal(v):
    if isinstance(v, dict):
        return "{" + ", ".join(f"{k}: {literal(x)}" for k, x in v.items()) + "}"
    if isinstance(v, list):
        return "[" + ", ".join(literal(x) for x in v) + "]"
    return json.dumps(v, ensure_ascii=False)


def main():
    comandos = []

    def gravar(consulta, **params):
        for nome, valor in params.items():
            consulta = re.sub(rf"\${nome}\b", lambda _: literal(valor), consulta)
        comandos.append(consulta + ";")
        return []

    carregar(gravar)
    # N2 e R1 sao recursivas: duas passagens bastam para esta base (conferido nos testes)
    for _ in range(2):
        comandos += [c + ";" for _, _, c in regras_hierarquia() + REGRAS]
    (RAIZ / "grafo" / "grafo.cypher").write_text(
        "// Gerado por src/exportar.py. ATENCAO: apaga o banco antes de carregar.\n"
        + "\n".join(comandos) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
