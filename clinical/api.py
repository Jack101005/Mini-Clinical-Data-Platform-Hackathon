from typing import Literal, Optional, Union

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from clinical.query import QueryEngine, QueryError


class Diagnosis(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["diagnosis"]
    code: Optional[str] = None
    text: Optional[str] = Field(None, max_length=100)


class Drug(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["drug"]
    name: Optional[str] = Field(None, max_length=100)
    code: Optional[str] = None


class Lab(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["lab"]
    code: str
    op: Literal[">", ">=", "<", "<=", "="] = ">"
    value: float


class CountRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    criteria: list[Union[Diagnosis, Drug, Lab]] = Field(min_length=1, max_length=6)


def create_app(db_path) -> FastAPI:
    engine = QueryEngine(db_path)
    app = FastAPI(title="Mini Clinical Data Platform", description="Counts only. Counts under 10 are refused.")

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.post("/count")
    def count(body: CountRequest):
        try:
            return engine.count([c.model_dump(exclude_none=True) for c in body.criteria])
        except QueryError as e:
            raise HTTPException(400, str(e)) from e

    @app.get("/research")
    def research():
        return engine.research()

    @app.get("/quality")
    def quality():
        return engine.quality()

    return app
