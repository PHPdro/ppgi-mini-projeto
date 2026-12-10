"""Converte ontologia/ontologia_carreiras.owl (Questao 5) em grafo de propriedades."""
import re
from pathlib import Path
from rdflib import Graph, Literal, RDF, RDFS, OWL, URIRef

RAIZ = Path(__file__).resolve().parent.parent
OWL_Q5 = RAIZ / "ontologia" / "ontologia_carreiras.owl"

# Rotulos da .owl que vieram truncados; corrigidos na conversao (o .owl nao e alterado)
CORRECOES = {"JavaScript": "JavaScript e TypeScript", "FastAPI": "FastAPI e REST APIs"}
# Inversas nao viram arestas: no grafo de propriedades a relacao e percorrida nos dois sentidos
INVERSAS = {"competenciaExigidaPor", "carreiraRecomendadaPara"}


def local(u) -> str:
    return str(u).split("#")[-1]


def tipo_relacao(p: str) -> str:
    return re.sub(r"(?<=[a-z])(?=[A-Z])", "_", p).upper()


def ler_owl():
    g = Graph()
    g.parse(OWL_Q5)
    nos, arestas = {}, []
    individuos = set(g.subjects(RDF.type, OWL.NamedIndividual))
    for s in individuos:
        nid = local(s)
        no = {"labels": set(), "props": {"id": nid}}
        for p, o in g.predicate_objects(s):
            if p == RDF.type:
                if o != OWL.NamedIndividual:
                    no["labels"].add(local(o))
            elif isinstance(o, Literal):
                v = o.toPython()
                no["props"][local(p)] = v.strip() if isinstance(v, str) else v
            elif o in individuos and local(p) not in INVERSAS:
                arestas.append((nid, tipo_relacao(local(p)), local(o)))
        if nid in CORRECOES:
            no["props"]["tituloExibicao"] = CORRECOES[nid]
        nos[nid] = no
    subclasses = sorted((local(a), local(b)) for a, b in g.subject_objects(RDFS.subClassOf)
                        if isinstance(a, URIRef) and isinstance(b, URIRef))
    return nos, sorted(arestas), subclasses


def carregar(run) -> dict:
    """Apaga o banco, grava os fatos AFIRMADOS no .owl e a hierarquia de classes."""
    nos, arestas, subclasses = ler_owl()
    run("MATCH (n) DETACH DELETE n")
    grupos = {}
    for n in nos.values():
        grupos.setdefault(tuple(sorted(n["labels"])), []).append(n["props"])
    for labels, linhas in grupos.items():
        run(f"UNWIND $linhas AS l MERGE (n:Entidade {{id: l.id}}) SET n += l, n:{':'.join(labels)}",
            linhas=linhas)
    for tipo in sorted({a[1] for a in arestas}):
        linhas = [{"s": s, "o": o} for s, t, o in arestas if t == tipo]
        run(f"UNWIND $linhas AS l MATCH (a:Entidade {{id: l.s}}) MATCH (b:Entidade {{id: l.o}}) "
            f"MERGE (a)-[r:{tipo}]->(b) SET r.inferido = false", linhas=linhas)
    run("UNWIND $pares AS p MERGE (a:Classe {id: p.a}) MERGE (b:Classe {id: p.b}) "
        "MERGE (a)-[:SUBCLASSE_DE]->(b)", pares=[{"a": a, "b": b} for a, b in subclasses])
    return {"individuos": len(nos), "relacoes_afirmadas": len(arestas), "subclasses": len(subclasses)}
