"""Typed data model for CVs, job descriptions, and analysis results."""

from pydantic import BaseModel, Field


class Experience(BaseModel):
    title: str
    company: str
    bullets: list[str] = []


class CV(BaseModel):
    name: str | None = None
    summary: str = ""
    skills: list[str] = Field(default=[], description="Normalized, lowercase skill names")
    experience: list[Experience] = []
    education: list[str] = []


class JobDescription(BaseModel):
    title: str
    company: str | None = None
    required_skills: list[str] = []
    nice_to_have_skills: list[str] = []
    responsibilities: list[str] = []


class Rewrite(BaseModel):
    original: str
    suggested: str
    reason: str


class AnalysisResult(BaseModel):
    score: int = Field(ge=0, le=100)
    matched_skills: list[str] = []
    missing_skills: list[str] = []
    rewrites: list[Rewrite] = []
