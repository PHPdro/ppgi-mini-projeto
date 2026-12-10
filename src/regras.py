"""Reasoner: encadeamento para frente com regras de producao em Cypher, ate o ponto fixo.
Cada regra indica de qual axioma da ontologia da Questao 5 ela veio."""
from converter import ler_owl

PERFIL = ("MATCH (c:Candidato) WHERE {cond} SET c:{classe}")


def _tem(rel, alvo):
    return f"(c)-[:{rel}]->(:Entidade {{id: '{alvo}'}})"


REGRAS = [
    ("R1", "preRequisitoDe é TransitiveProperty",
     "MATCH (a)-[:PRE_REQUISITO_DE]->(b)-[:PRE_REQUISITO_DE]->(c) WHERE a <> c "
     "MERGE (a)-[r:PRE_REQUISITO_DE]->(c) ON CREATE SET r.inferido = true, r.regra = 'R1'"),
    ("R2", "complementarA é SymmetricProperty",
     "MATCH (a)-[:COMPLEMENTAR_A]->(b) "
     "MERGE (b)-[r:COMPLEMENTAR_A]->(a) ON CREATE SET r.inferido = true, r.regra = 'R2'"),
    ("R3", "CarreiraAltaDemanda ≡ Carreira com indiceDemandaMercado >= 8",
     "MATCH (c:CarreiraProfissional) WHERE c.indiceDemandaMercado >= 8 SET c:CarreiraAltaDemanda"),
    ("R4", "CarreiraRemota ≡ Carreira que ofereceModalidade Remoto",
     "MATCH (c:CarreiraProfissional)-[:OFERECE_MODALIDADE]->(:Entidade {id: 'Remoto'}) SET c:CarreiraRemota"),
    ("R5", "CarreiraAdequadaEntrada ≡ Carreira com nivelMinimoExigido Junior",
     "MATCH (c:CarreiraProfissional)-[:NIVEL_MINIMO_EXIGIDO]->(:Entidade {id: 'Junior'}) "
     "SET c:CarreiraAdequadaEntrada"),
    ("R6", "CandidatoPerfilDadosIA ≡ interesse em IA e possui Python",
     PERFIL.format(cond=_tem("TEM_INTERESSE_EM", "AreaInteligenciaArtificial") + " AND "
                   + _tem("POSSUI_COMPETENCIA", "Python"), classe="CandidatoPerfilDadosIA")),
    ("R7", "CandidatoPerfilWebFullStack ≡ possui JavaScript e SQL",
     PERFIL.format(cond=_tem("POSSUI_COMPETENCIA", "JavaScript") + " AND "
                   + _tem("POSSUI_COMPETENCIA", "SQL"), classe="CandidatoPerfilWebFullStack")),
    ("R8", "CandidatoPerfilInfraCloud ≡ possui Linux e Docker",
     PERFIL.format(cond=_tem("POSSUI_COMPETENCIA", "Linux") + " AND "
                   + _tem("POSSUI_COMPETENCIA", "Docker"), classe="CandidatoPerfilInfraCloud")),
    # ---- regras NOVAS: nao existiam na ontologia da Questao 5 ----
    ("N1", "NOVA: quem possui uma competência domina também os pré-requisitos dela (hipótese)",
     "MATCH (c:Candidato)-[:POSSUI_COMPETENCIA]->(k) "
     "MERGE (c)-[r:DOMINA]->(k) ON CREATE SET r.inferido = false"),
    ("N2", "NOVA: propaga DOMINA para trás pela relação de pré-requisito",
     "MATCH (c:Candidato)-[:DOMINA]->(k)<-[:PRE_REQUISITO_DE]-(p) "
     "MERGE (c)-[r:DOMINA]->(p) ON CREATE SET r.inferido = true, r.regra = 'N2'"),
]


def regras_hierarquia():
    """subClassOf: um rotulo por superclasse, geradas a partir da propria ontologia."""
    return [(f"H{i}", f"{a} subClassOf {b}", f"MATCH (x:{a}) SET x:{b}")
            for i, (a, b) in enumerate(ler_owl()[2], 1)]


Q_TAMANHO = ("MATCH (n:Entidade) OPTIONAL MATCH (n)-[r]->() "
             "WITH n, count(r) AS saidas "
             "RETURN sum(saidas) AS arestas, sum(size(labels(n))) AS rotulos")


def raciocinar(run) -> int:
    """Aplica todas as regras ate nada mudar. Devolve o numero de passagens."""
    todas = regras_hierarquia() + REGRAS
    antes = None
    for passagem in range(1, 20):
        for _, _, cypher in todas:
            run(cypher)
        agora = run(Q_TAMANHO)[0]
        if agora == antes:
            return passagem
        antes = agora
    raise RuntimeError("O reasoner não atingiu o ponto fixo")


# Restricoes da ontologia checadas em mundo fechado (uma linha = uma violacao)
VALIDACOES = [
    ("Carreira com menos de 2 competências (minQualifiedCardinality 2)",
     "MATCH (c:CarreiraProfissional) OPTIONAL MATCH (c)-[:EXIGE_COMPETENCIA]->(k:Competencia) "
     "WITH c, count(k) AS n WHERE n < 2 RETURN c.id AS id"),
    ("Carreira sem área (someValuesFrom)",
     "MATCH (c:CarreiraProfissional) OPTIONAL MATCH (c)-[:PERTENCE_AREA]->(a:AreaAtuacao) "
     "WITH c, count(a) AS n WHERE n = 0 RETURN c.id AS id"),
    ("Competência técnica e comportamental ao mesmo tempo (disjointWith)",
     "MATCH (k:CompetenciaTecnica:CompetenciaComportamental) RETURN k.id AS id"),
    ("Mais de um nível mínimo (FunctionalProperty)",
     "MATCH (c)-[:NIVEL_MINIMO_EXIGIDO]->(n) WITH c, count(n) AS q WHERE q > 1 RETURN c.id AS id"),
    ("Ciclo de pré-requisitos",
     "MATCH (a)-[:PRE_REQUISITO_DE]->(b)-[:PRE_REQUISITO_DE]->(a) RETURN a.id AS id"),
]


def validar(run) -> list[str]:
    return [f"{nome}: {linha['id']}" for nome, q in VALIDACOES for linha in run(q)]


def preparar(run) -> dict:
    from converter import carregar
    resumo = carregar(run)
    resumo["passagens_do_reasoner"] = raciocinar(run)
    erros = validar(run)
    if erros:
        raise ValueError("Base inconsistente:\n" + "\n".join(erros))
    return resumo
