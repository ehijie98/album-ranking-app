from pydantic import BaseModel
from typing import Literal
from uuid import UUID


class Choice(BaseModel):
    album_a: str
    album_b: str
    winner: str


class RankingRequest(BaseModel):
    album_ids: list[str]
    choices: list[Choice]


class ComparisonResponse(BaseModel):
    status: Literal["compare"]
    album_a: str
    album_b: str


class RankingCompleteResponse(BaseModel):
    status: Literal["done"]
    ranking: list[str]


class ArtistResponse(BaseModel):
    id: str
    name: str
    disambiguation: str


class AlbumResponse(BaseModel):
    id: str
    title: str
    release_date: str | None = None


class CreateRankingRequest(BaseModel):
    artist_id: str
    album_ids: list[str]


class RankingSessionResponse(BaseModel):
    id: UUID
    artist_id: str
    album_ids: list[str]
