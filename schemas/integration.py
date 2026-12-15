from typing import Annotated, Literal
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict, StringConstraints

Name=Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=100)]
Description=Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=1600)]

class Input(BaseModel):
    model_config=ConfigDict(extra="forbid", populate_by_name=True)

class Login(Input):
    email: Annotated[str,StringConstraints(strip_whitespace=True,max_length=254,pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")]
    password: str=Field(min_length=6,max_length=256)

class Register(Login):
    name: Name

class Point(Input):
    name: Name
    lat: float=Field(ge=-90,le=90,allow_inf_nan=False)
    lng: float=Field(ge=-180,le=180,allow_inf_nan=False)

class Publication(Input):
    title: Name
    description: Description
    category: Name
    waypoints: list[Point]=Field(min_length=2,max_length=150)
    photos: list[UUID]=Field(default_factory=list,max_length=4)

class Profile(Input):
    name: Name
    avatar: str | None=Field(None,max_length=500000)
    bio: str | None=Field(None,max_length=1600)
    location: str | None=Field(None,max_length=160)
    preferences: list[Name]=Field(default_factory=list,max_length=60)

class Vote(Input):
    rating: int=Field(ge=1,le=5,strict=True)
    comment: Description

class Like(Input):
    liked: bool

class Favorite(Input):
    saved: bool

class Collection(Input):
    name: Name
    visibility: Literal["private","public"]="private"
    route_ids: list[int]=Field(default_factory=list,alias="routeIds",max_length=500)

class Visit(Input):
    route_id: int=Field(alias="routeId",gt=0)

class Incident(Visit):
    description: Description

class Report(Input):
    reason: Description

class Action(Input):
    action: Name
