"""Works out the best theatres, using a formula that can explain itself.

Weights: distance 40, rating 25, suitable shows 20, price 10, seats left 5.
"""

import math
from dataclasses import dataclass

WEIGHTS = {"distance": 40, "rating": 25, "shows": 20, "price": 10, "seats": 5}
# A theatre starts from five imaginary 3.5-star reviews, so one 5-star review can't win.
PRIOR_REVIEWS = 5
PRIOR_RATING = 3.5
PLENTY_OF_SHOWS = 10


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Straight-line distance over the earth's surface."""
    a, b = math.radians(lat1), math.radians(lat2)
    half_lat, half_lon = (b - a) / 2, math.radians(lon2 - lon1) / 2
    h = math.sin(half_lat) ** 2 + math.cos(a) * math.cos(b) * math.sin(half_lon) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def fair_rating(rating: float | None, reviews: int) -> float:
    total = (rating or 0) * reviews + PRIOR_RATING * PRIOR_REVIEWS
    return total / (reviews + PRIOR_REVIEWS)


@dataclass
class Facts:
    distance: float
    rating: float | None
    reviews: int
    shows: int
    price: int
    share_left: float


def score(facts: Facts, cheapest: int) -> int:
    """0 to 100. Every part is between 0 and 1 before its weight is applied."""
    parts = {
        "distance": 1 / (1 + facts.distance / 5),  # half marks at 5 km
        "rating": (fair_rating(facts.rating, facts.reviews) - 1) / 4,
        "shows": min(facts.shows / PLENTY_OF_SHOWS, 1),
        "price": cheapest / facts.price if facts.price else 1,
        "seats": facts.share_left,
    }
    return round(sum(WEIGHTS[name] * value for name, value in parts.items()))


def reason(facts: Facts, place: str, showing: str) -> str:
    """place is "away" or "from the centre of Chennai"."""
    parts = [f"{facts.distance:.1f} km {place}"]
    if facts.rating is not None:
        people = "1 person" if facts.reviews == 1 else f"{facts.reviews} people"
        parts.append(f"rated {facts.rating:.1f} by {people}")
    parts.append(showing)
    rupees = f"{facts.price / 100:,.2f}".removesuffix(".00")
    return ", ".join(parts) + f", tickets from ₹{rupees}"
