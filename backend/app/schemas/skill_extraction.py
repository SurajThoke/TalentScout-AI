from typing import Literal

from pydantic import BaseModel, Field


class ExtractedSkill(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    requirement: Literal["required", "preferred", "unspecified"]
    category: Literal["language", "framework", "database", "cloud", "devops", "analytics",
                      "ai", "security", "business", "soft", "certification", "other"]
    excerpt: str = Field(min_length=1, max_length=240)
    conditional: bool = False


class PostingSkillExtraction(BaseModel):
    posting_id: str
    status: Literal["ok", "failed"]
    skills: list[ExtractedSkill]


class SkillBatchExtraction(BaseModel):
    batch_id: str
    postings: list[PostingSkillExtraction]
