from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping


DEFAULT_PET_ID = "khewvew"


@dataclass(frozen=True, slots=True)
class PetDefinition:
    pet_id: str
    name: str
    sprite_directory: str
    food_name: str | None
    food_sprite: str | None
    mood_clips: Mapping[str, str]
    special_behavior: str | None = None


_KHEWVEW_CLIPS = MappingProxyType(
    {
        "idle": "idle",
        "happy": "happy",
        "excited": "excited",
        "curious": "curious",
        "suspicious": "suspicious",
        "sleepy": "sleepy",
        "sleeping": "sleepy",
        "shocked": "shocked",
        "disappointed": "suspicious",
        "mouth_open": "mouth_open",
        "eating_spider": "eating",
        "angry": "angry",
        "vanishing": "idle",
    }
)
_COMMON_CLIPS = {
    "idle": "idle",
    "happy": "happy",
    "excited": "excited",
    "curious": "curious",
    "suspicious": "suspicious",
    "sleepy": "sleeping",
    "sleeping": "sleeping",
    "shocked": "shocked",
    "disappointed": "suspicious",
    "mouth_open": "eating",
    "eating_spider": "eating",
    "angry": "angry",
    "vanishing": "idle",
}

PET_REGISTRY: Mapping[str, PetDefinition] = MappingProxyType(
    {
        "khewvew": PetDefinition(
            pet_id="khewvew",
            name="KhewVew",
            sprite_directory="sprites",
            food_name="spider",
            food_sprite="sprites/spider/frame_00.png",
            mood_clips=_KHEWVEW_CLIPS,
        ),
        "momo": PetDefinition(
            pet_id="momo",
            name="Momo",
            sprite_directory="pets/momo/sprites",
            food_name="rat",
            food_sprite="pets/momo/rat.png",
            mood_clips=MappingProxyType(dict(_COMMON_CLIPS)),
        ),
        "bobo": PetDefinition(
            pet_id="bobo",
            name="Bobo",
            sprite_directory="pets/bobo/sprites",
            food_name="strawberry",
            food_sprite="pets/bobo/strawberry.png",
            mood_clips=MappingProxyType(dict(_COMMON_CLIPS)),
        ),
        "yume": PetDefinition(
            pet_id="yume",
            name="Piku",
            sprite_directory="pets/yume/sprites",
            food_name=None,
            food_sprite=None,
            mood_clips=MappingProxyType(
                {
                    **_COMMON_CLIPS,
                    "mouth_open": "shocked",
                    "eating_spider": "happy",
                    "vanishing": "vanishing",
                }
            ),
            special_behavior="float_vanish",
        ),
    }
)


def get_pet_definition(pet_id: str) -> PetDefinition:
    try:
        return PET_REGISTRY[pet_id]
    except KeyError as error:
        raise ValueError(f"Unknown pet: {pet_id}") from error
