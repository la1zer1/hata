from dataclasses import dataclass


@dataclass
class Listing:
    source: str
    external_id: str
    url: str
    title: str
    price: int | None = None
    address: str = ""
    description: str = ""
    image: str = ""
    latitude: float | None = None
    longitude: float | None = None

