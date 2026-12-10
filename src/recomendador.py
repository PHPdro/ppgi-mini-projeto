"""Recomendacao: grava o candidato, roda o reasoner, consulta o grafo e pontua.
A ontologia da Questao 5 nao tinha regra de recomendacao; esta camada e nova."""
from regras import raciocinar, validar

NIVEIS = ["Junior", "Pleno", "Senior"]
PESOS = {"competencias": 50, "interesse": 25, "modalidade": 10, "salario": 10, "demanda": 5,
         "nivel_acima": -15}

Q_APAGAR = "MATCH (c:Candidato {id: $id}) DETACH DELETE c"
Q_CRIAR = ("CREATE (c:Entidade:Candidato {id: $id, tituloExibicao: $nome, "
           "pretensaoSalarialMinima: $salario})")
Q_LIGAR = {rel: f"MATCH (c:Candidato {{id: $id}}) UNWIND $alvos AS a MATCH (x:Entidade {{id: a}}) "
                f"MERGE (c)-[r:{rel}]->(x) SET r.inferido = false"
           for rel in ("POSSUI_COMPETENCIA", "TEM_INTERESSE_EM", "PREFERE_MODALIDADE", "POSSUI_NIVEL_ATUAL")}

Q_CARREIRAS = """MATCH (k:CarreiraProfissional)-[:EXIGE_COMPETENCIA]->(x:Competencia)
WITH k, collect(x.id) AS exigidas
MATCH (k)-[:PERTENCE_AREA]->(a)
WITH k, exigidas, collect(a.id) AS areas
MATCH (k)-[:OFERECE_MODALIDADE]->(m)
WITH k, exigidas, areas, collect(m.id) AS modalidades
MATCH (k)-[:NIVEL_MINIMO_EXIGIDO]->(n)
RETURN k.id AS id, k.tituloExibicao AS titulo, k.salarioMedioMensal AS salario,
       k.indiceDemandaMercado AS demanda, labels(k) AS classes, exigidas, areas, modalidades,
       n.id AS nivel"""

Q_DOMINA = "MATCH (:Candidato {id: $id})-[r:DOMINA]->(k) RETURN k.id AS id, r.inferido AS inferido"
Q_PREREQ = "MATCH (p:Competencia)-[:PRE_REQUISITO_DE]->(k:Competencia) RETURN p.id AS pre, k.id AS alvo"
Q_PERFIS = "MATCH (c:Candidato {id: $id}) RETURN labels(c) AS classes"
Q_NOMES = "MATCH (n:Entidade) RETURN n.id AS id, n.tituloExibicao AS nome"
Q_MARCAR = ("MATCH (c:Candidato {id: $id}) UNWIND $recs AS rec "
            "MATCH (k:CarreiraProfissional {id: rec.carreira}) "
            "MERGE (c)-[r:RECEBE_RECOMENDACAO_DE]->(k) SET r.pontos = rec.pontos, r.inferido = true")


def ordenar_estudo(faltam: set, prereqs: dict) -> list:
    """Ordem topologica: nunca sugere algo antes dos pre-requisitos."""
    ordem, resto = [], set(faltam)
    while resto:
        livres = sorted(k for k in resto if not (prereqs.get(k, set()) & resto))
        if not livres:
            raise ValueError("Ciclo de pré-requisitos")
        ordem += livres
        resto -= set(livres)
    return ordem


def recomendar(run, perfil: dict) -> dict:
    cid = "CandidatoConsulta"
    run(Q_APAGAR, id=cid)
    run(Q_CRIAR, id=cid, nome=perfil["nome"], salario=float(perfil["pretensao"]))
    for rel, alvos in (("POSSUI_COMPETENCIA", perfil["competencias"]),
                       ("TEM_INTERESSE_EM", perfil["interesses"]),
                       ("PREFERE_MODALIDADE", [perfil["modalidade"]]),
                       ("POSSUI_NIVEL_ATUAL", [perfil["nivel"]])):
        run(Q_LIGAR[rel], id=cid, alvos=alvos)
    raciocinar(run)
    erros = validar(run)
    if erros:
        raise ValueError("; ".join(erros))

    nomes = {l["id"]: l["nome"] for l in run(Q_NOMES)}
    domina = {l["id"]: l["inferido"] for l in run(Q_DOMINA, id=cid)}
    prereqs = {}
    for l in run(Q_PREREQ):
        prereqs.setdefault(l["alvo"], set()).add(l["pre"])
    perfis = [c for c in run(Q_PERFIS, id=cid)[0]["classes"] if c.startswith("CandidatoPerfil")]

    resultado = []
    for k in run(Q_CARREIRAS):
        tem = [x for x in k["exigidas"] if x in domina]
        interesse = bool(set(k["areas"]) & set(perfil["interesses"]))
        # so entra quem tem alguma ligacao real: interesse ou pelo menos metade das competencias
        cobertura = len(tem) / len(k["exigidas"])
        if not interesse and cobertura < 0.5:
            continue
        faltam = set()
        pendentes = [x for x in k["exigidas"] if x not in domina]
        while pendentes:
            x = pendentes.pop()
            if x not in domina and x not in faltam:
                faltam.add(x)
                pendentes += list(prereqs.get(x, ()))
        acima = max(0, NIVEIS.index(k["nivel"]) - NIVEIS.index(perfil["nivel"]))
        partes = {
            "competências já dominadas": round(PESOS["competencias"] * cobertura, 1),
            "área de interesse": PESOS["interesse"] if interesse else 0,
            "modalidade preferida": PESOS["modalidade"] if perfil["modalidade"] in k["modalidades"] else 0,
            "atende pretensão salarial": PESOS["salario"] if k["salario"] >= perfil["pretensao"] else 0,
            "demanda de mercado": round(PESOS["demanda"] * k["demanda"] / 10, 1),
            "nível exigido acima do atual": PESOS["nivel_acima"] * acima,
        }
        resultado.append({
            "id": k["id"], "titulo": k["titulo"], "salario": k["salario"], "demanda": k["demanda"],
            "nivel": k["nivel"], "modalidades": sorted(k["modalidades"]),
            "classes": sorted(c for c in k["classes"] if c in
                              ("CarreiraAltaDemanda", "CarreiraRemota", "CarreiraAdequadaEntrada")),
            "tem": sorted(nomes[x] for x in tem),
            "trilha": [nomes[x] for x in ordenar_estudo(faltam, prereqs)],
            "partes": partes, "pontos": round(sum(partes.values()), 1)})
    resultado.sort(key=lambda r: (-r["pontos"], r["id"]))
    resultado = resultado[:5]
    run(Q_MARCAR, id=cid, recs=[{"carreira": r["id"], "pontos": r["pontos"]} for r in resultado])
    return {"candidato": perfil["nome"], "perfis": sorted(perfis),
            "dominadas": sorted(nomes[k] for k, inf in domina.items() if not inf),
            "deduzidas": sorted(nomes[k] for k, inf in domina.items() if inf),
            "carreiras": resultado}


# Os tres candidatos que ja existiam na ontologia da Questao 5
PRESETS = {
    "Ana": {"nome": "Ana Silva", "competencias": ["Python", "Estatistica", "MachineLearning", "SQL"],
            "interesses": ["AreaInteligenciaArtificial"], "modalidade": "Remoto", "nivel": "Pleno",
            "pretensao": 10000},
    "Lucas": {"nome": "Lucas Mendes", "competencias": ["JavaScript", "React", "SQL"],
              "interesses": ["AreaDesenvolvimentoWeb"], "modalidade": "Remoto", "nivel": "Junior",
              "pretensao": 6500},
    "Carla": {"nome": "Carla Rocha", "competencias": ["Linux", "Docker", "Python"],
              "interesses": ["AreaCloudDevOps"], "modalidade": "Hibrido", "nivel": "Pleno",
              "pretensao": 11000},
}
