# Recomendação de carreira: da ontologia OWL (Questão 5) ao grafo de conhecimento

## Rodar (precisa só do Docker)
    docker compose up --build
- Aplicação: http://localhost:8000
- Neo4j Browser: http://localhost:7474 (usuário `neo4j`, senha `senha12345`)
- Consultas para demonstrar: `consultas.cypher` (as 5 e 6 pedem uma recomendação feita antes)

## Estrutura
- `ontologia/ontologia_carreiras.owl` – ontologia original da Questão 5, sem alterações
- `src/converter.py` – OWL → grafo de propriedades
- `src/regras.py` – reasoner (regras em Cypher até o ponto fixo) e validações
- `src/recomendador.py` – candidato, pontuação e trilha de estudo
- `app.py`, `src/pagina.html` – API e interface
- `grafo/grafo.cypher` – arquivo do grafo

## Testes (precisa de Java 17 ou 21 para o Pellet)
    pip install -r requirements-dev.txt && pytest -q
O Cypher dos testes roda no FalkorDB embutido (openCypher), não no Neo4j.
