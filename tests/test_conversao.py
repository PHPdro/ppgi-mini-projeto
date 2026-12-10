"""Compara o reasoner do grafo com o Pellet rodando sobre a ontologia original.
O Cypher roda no FalkorDB embutido (openCypher), NAO no Neo4j."""
import random
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
import pytest
from converter import OWL_Q5, ler_owl
from regras import preparar, raciocinar, validar
from recomendador import recomendar, PRESETS, Q_CRIAR, Q_LIGAR

CLASSES = ["CarreiraAltaDemanda", "CarreiraRemota", "CarreiraAdequadaEntrada",
           "CandidatoPerfilDadosIA", "CandidatoPerfilWebFullStack", "CandidatoPerfilInfraCloud"]


def motor(pasta):
    redislite = pytest.importorskip("redislite")
    g = redislite.FalkorDB(str(pasta / "t.db")).select_graph("t")

    def run(q, **p):
        r = g.query(q, p)
        h = [x[1] for x in r.header]
        return [dict(zip(h, l)) for l in r.result_set]
    return run


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    r = motor(tmp_path_factory.mktemp("db"))
    preparar(r)
    return r


def sorteados(n=40):
    nos = ler_owl()[0]
    comp = sorted(i for i, x in nos.items() if "AreaAtuacao" not in x["labels"] and any(
        l.startswith(("Linguagem", "Framework", "Fundamento", "Competencia")) for l in x["labels"]))
    areas = sorted(i for i, x in nos.items() if "AreaAtuacao" in x["labels"])
    rnd = random.Random(42)
    return {f"Sorteado{i}": (rnd.sample(comp, rnd.randint(1, 7)), rnd.sample(areas, rnd.randint(1, 2)))
            for i in range(n)}


def test_equivalencia_com_pellet(run):
    owlready2 = pytest.importorskip("owlready2")
    mundo = owlready2.World()
    onto = mundo.get_ontology(str(OWL_Q5)).load()
    candidatos = sorteados()
    with onto:
        for nome, (comp, areas) in candidatos.items():
            c = onto.Candidato(nome)
            c.possuiCompetencia = [onto[x] for x in comp]
            c.temInteresseEm = [onto[a] for a in areas]
    with onto:
        owlready2.sync_reasoner_pellet(mundo, infer_property_values=True,
                                       infer_data_property_values=True, debug=0)
    for nome, (comp, areas) in candidatos.items():
        run(Q_CRIAR, id=nome, nome=nome, salario=0.0)
        run(Q_LIGAR["POSSUI_COMPETENCIA"], id=nome, alvos=comp)
        run(Q_LIGAR["TEM_INTERESSE_EM"], id=nome, alvos=areas)
    raciocinar(run)

    for classe in CLASSES:
        pellet = {i.name for i in onto[classe].instances()}
        grafo = {l["id"] for l in run(f"MATCH (n:{classe}) RETURN n.id AS id")}
        assert grafo == pellet, classe
        assert pellet, f"{classe} sem instâncias: teste não prova nada"
    for prop, rel in (("preRequisitoDe", "PRE_REQUISITO_DE"), ("complementarA", "COMPLEMENTAR_A")):
        # valores que o Pellet materializou em cada competencia
        pellet = {(s.name, o.name) for s in onto.Competencia.instances() for o in getattr(s, prop)}
        grafo = {(l["a"], l["b"]) for l in run(f"MATCH (a)-[:{rel}]->(b) RETURN a.id AS a, b.id AS b")}
        assert grafo == pellet, prop


def test_base_valida_e_restricoes_detectam_erro(tmp_path):
    r = motor(tmp_path)
    preparar(r)
    assert validar(r) == []
    r("MATCH (:Entidade {id:'Docker'}) MATCH (b:Entidade {id:'Docker'}) "
      "MATCH (a:Entidade {id:'Linux'}) MERGE (b)-[:PRE_REQUISITO_DE]->(a)")
    r("MATCH (c:Entidade {id:'DesenvolvedorFrontend'})-[e:PERTENCE_AREA]->() DELETE e")
    erros = " ".join(validar(r))
    assert "Ciclo" in erros and "sem área" in erros


@pytest.mark.parametrize("quem,primeira", [("Ana", "CientistaDeDados"),
                                           ("Lucas", "EngenheiroFullStack"),
                                           ("Carla", "EngenheiroDevOpsCloud")])
def test_recomendacao(run, quem, primeira):
    r = recomendar(run, PRESETS[quem])
    assert r["carreiras"][0]["id"] == primeira
    assert all(c["partes"] for c in r["carreiras"])


def test_trilha_respeita_prerequisitos(run):
    r = recomendar(run, {**PRESETS["Ana"], "competencias": []})
    ml = next(c for c in r["carreiras"] if c["id"] == "EngenheiroMachineLearning")
    t = ml["trilha"]
    assert t.index("Logica de Programacao e Algoritmos") < t.index("Python") \
        < t.index("Aprendizado de Maquina (Machine Learning)") \
        < t.index("Deep Learning e Modelos de Linguagem (LLMs)")
