"""API + interface (visual herdado da Questao 5), agora sobre o grafo no Neo4j."""
import sys
import threading
from contextlib import asynccontextmanager
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "src"))
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from banco import conectar
from recomendador import recomendar, PRESETS, NIVEIS, Q_CARREIRAS, Q_DOMINA
from regras import REGRAS, regras_hierarquia, preparar

AQUI = Path(__file__).parent
estado = {}
trava = threading.Lock()  # um unico no de candidato: uma consulta por vez


@asynccontextmanager
async def ciclo(app):
    estado["run"] = conectar()
    estado["resumo"] = preparar(estado["run"])
    yield


app = FastAPI(title="Recomendação de carreira com Grafo de Conhecimento", lifespan=ciclo)


class Perfil(BaseModel):
    nome: str = Field(min_length=2, max_length=80)
    competencias: list[str] = []
    interesses: list[str] = Field(min_length=1)
    modalidade: str
    nivel: str
    pretensao: float = Field(ge=0)


def listar(rotulo):
    return estado["run"](f"MATCH (n:{rotulo}) RETURN n.id AS id, n.tituloExibicao AS titulo ORDER BY titulo")


@app.get("/api/opcoes")
def opcoes():
    return {"competencias": listar("Competencia"), "interesses": listar("AreaAtuacao"),
            "modalidades": listar("ModalidadeTrabalho"), "niveis": NIVEIS, "presets": PRESETS,
            "resumo": estado["resumo"],
            "regras": [{"id": i, "origem": d, "cypher": c} for i, d, c in REGRAS + regras_hierarquia()],
            "consultas": {"carreiras": Q_CARREIRAS, "competências dominadas": Q_DOMINA}}


@app.post("/api/recomendar")
def api_recomendar(p: Perfil):
    validos = {"competencias": listar("Competencia"), "interesses": listar("AreaAtuacao"),
               "modalidade": listar("ModalidadeTrabalho")}
    ids = {k: {x["id"] for x in v} for k, v in validos.items()}
    if (set(p.competencias) - ids["competencias"] or set(p.interesses) - ids["interesses"]
            or p.modalidade not in ids["modalidade"] or p.nivel not in NIVEIS):
        raise HTTPException(400, "Valor que não existe no grafo")
    with trava:
        return recomendar(estado["run"], p.model_dump())


@app.get("/", response_class=HTMLResponse)
def pagina():
    html = (AQUI / "src" / "pagina.html").read_text(encoding="utf-8")
    return html.replace("/*ESTILO*/", (AQUI / "src" / "estilo.css").read_text(encoding="utf-8"))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
