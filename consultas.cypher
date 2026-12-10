// 1. Hierarquia de classes herdada da ontologia
MATCH p = (:Classe)-[:SUBCLASSE_DE]->(:Classe) RETURN p;

// 2. Competencias e pre-requisitos
MATCH p = (:Competencia)-[:PRE_REQUISITO_DE]->(:Competencia) RETURN p;

// 3. O que estava no .owl x o que o reasoner deduziu (transitividade)
MATCH (a:Entidade {id: 'LogicaProgramacao'})-[r:PRE_REQUISITO_DE]->(b)
RETURN b.tituloExibicao AS competencia, r.inferido AS inferido, r.regra AS regra
ORDER BY inferido, competencia;

// 4. Classificacao automatica: ninguem rotulou estas carreiras a mao
MATCH (c:CarreiraAdequadaEntrada:CarreiraRemota) RETURN c.tituloExibicao, labels(c);

// 5. Candidato da ultima consulta na interface
MATCH p = (:Candidato {id: 'CandidatoConsulta'})-[:DOMINA|RECEBE_RECOMENDACAO_DE|TEM_INTERESSE_EM]->() RETURN p;

// 6. Lacunas por carreira recomendada (negacao: mundo fechado)
MATCH (c:Candidato {id: 'CandidatoConsulta'})-[:RECEBE_RECOMENDACAO_DE]->(k)-[:EXIGE_COMPETENCIA]->(x)
WHERE NOT (c)-[:DOMINA]->(x)
RETURN k.tituloExibicao AS carreira, collect(x.tituloExibicao) AS faltam;

// 7. Relacoes afirmadas x inferidas
MATCH ()-[r]->() WHERE r.inferido IS NOT NULL RETURN r.inferido AS inferido, count(*) AS total;
