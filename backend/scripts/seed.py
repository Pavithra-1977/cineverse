"""Fills the database with sample data. Safe to run more than once.

python -m scripts.seed                   cities, movies and file storage
python -m scripts.seed --demo-accounts   also three demo logins, four theatres and shows

Running it again also refills the coming week with shows.

Every movie, person and theatre here is invented for this educational project.
"""

import argparse
import asyncio
import getpass
import re
import uuid
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_engine, get_session_factory
from app.models import (
    City,
    Movie,
    MovieCredit,
    Role,
    Screen,
    Seat,
    SeatCategory,
    Show,
    ShowPrice,
    Theatre,
    TheatreMovie,
    User,
    UserRole,
    VendorProfile,
    VendorStatus,
)
from app.services.storage import get_storage
from scripts.supabase_admin import find_or_create_login

INDIA = ZoneInfo("Asia/Kolkata")
POSTERS = Path(__file__).parent / "posters"

CITIES = [
    ("Bengaluru", "Karnataka", 12.971600, 77.594600),
    ("Chennai", "Tamil Nadu", 13.082700, 80.270700),
    ("Coimbatore", "Tamil Nadu", 11.016800, 76.955800),
    ("Delhi", "Delhi", 28.613900, 77.209000),
    ("Hyderabad", "Telangana", 17.385000, 78.486700),
    ("Kochi", "Kerala", 9.931200, 76.267300),
    ("Kolkata", "West Bengal", 22.572600, 88.363900),
    ("Mumbai", "Maharashtra", 19.076000, 72.877700),
    ("Pune", "Maharashtra", 18.520400, 73.856700),
]

# title, description, minutes, days from today, age, genres, languages, formats, cast, director
MOVIES = [
    ("Monsoon Protocol", "A flood engineer has one night to stop a dam failing above her home town.",
     138, -12, "UA 13+", ["Thriller", "Drama"], ["Tamil", "Hindi"], ["2D"],
     ["Ira Velan", "Dev Marathe"], "Nila Karthik"),
    ("The Last Lamplighter", "An old man keeps a hill town's street lamps burning, whatever the council says.",
     121, -20, "U", ["Drama", "Family"], ["Malayalam", "Tamil"], ["2D"],
     ["Joseph Panikar", "Anjali Roy"], "Sanu Mathew"),
    ("Orbit of Marigolds", "Two rival botanists try to grow the first garden on a space station.",
     146, -5, "UA 7+", ["Science Fiction", "Romance"], ["Hindi", "English"], ["2D", "3D"],
     ["Tara Sehgal", "Kabir Anand"], "Rhea Dutta"),
    ("Autorickshaw Heist", "Four drivers plan to steal back the savings a finance company took from them.",
     129, -8, "UA 13+", ["Comedy", "Action"], ["Kannada", "Telugu", "Hindi"], ["2D"],
     ["Manju Gowda", "Raghu Prabhu", "Sithara Bai"], "Kiran Shetty"),
    ("Whispers at Stepwell Nine", "A restoration crew hears voices that seem to know their names.",
     112, -3, "A", ["Horror", "Thriller"], ["Hindi", "Telugu"], ["2D"],
     ["Naina Suri", "Vikram Rao"], "Adil Qureshi"),
    ("Captain Kutty and the Paper Fleet", "A girl's paper boats sail off to rescue her brother's lost kite.",
     98, -15, "U", ["Animation", "Family"], ["Tamil", "Malayalam", "English"], ["2D", "3D"],
     ["Voice of Meera Das", "Voice of Arun Pillai"], "Leela Thomas"),
    ("Second Innings Express", "A retired train guard forms a cricket team from his old passengers.",
     134, 14, "U", ["Comedy", "Drama"], ["Hindi", "Marathi"], ["2D"],
     ["Prakash Jadhav", "Sunita Kale"], "Omkar Bhide"),
    ("Neon Chariot", "In a flooded future Chennai, a courier carries a package everyone wants.",
     151, 28, "UA 16+", ["Science Fiction", "Action"], ["Tamil", "Telugu", "Hindi"], ["2D", "3D"],
     ["Yazhini Selvan", "Rohan Iyer"], "Aravind Bala"),
]  # fmt: skip

# name, city, address, latitude, longitude, facilities, price compared with PRICES
THEATRES = [
    ("Marigold Talkies", "Chennai", "14 Temple Tank Road, Mylapore", 13.033400, 80.267700,
     ["Parking", "Snack bar", "Wheelchair access"], 100),
    ("Lantern House Cinema", "Chennai", "3 Canal Bank Street, Adyar", 13.006700, 80.257400,
     ["Snack bar", "Recliner seats"], 125),
    ("Velvet Arc", "Chennai", "88 Silk Weavers Lane, T. Nagar", 13.041800, 80.234100,
     ["Parking", "Metro nearby", "Hearing loop"], 80),
    ("Cardamom Pictures", "Kochi", "5 Spice Market Road, Ernakulam", 9.981600, 76.299900,
     ["Parking", "Snack bar", "Baby changing"], 90),
]  # fmt: skip

# rows A to H: the front is Silver, the back row is Recliner
ROW_CATEGORIES = [SeatCategory.SILVER] * 2 + [SeatCategory.GOLD] * 3
ROW_CATEGORIES += [SeatCategory.PLATINUM] * 2 + [SeatCategory.RECLINER]
PRICES = {
    SeatCategory.SILVER: 12000,
    SeatCategory.GOLD: 18000,
    SeatCategory.PLATINUM: 24000,
    SeatCategory.RECLINER: 38000,
}
COLUMNS = 12


async def add_cities(db: AsyncSession) -> None:
    rows = [dict(name=n, state=s, latitude=a, longitude=b) for n, s, a, b in CITIES]
    await db.execute(insert(City).values(rows).on_conflict_do_nothing(index_elements=["name"]))


async def add_movies(db: AsyncSession) -> int:
    existing = set(
        await db.scalars(select(Movie.title).where(Movie.created_by_vendor_id.is_(None)))
    )
    added = 0
    for title, about, minutes, days, age, genres, languages, formats, cast, director in MOVIES:
        if title in existing:
            continue
        movie = Movie(
            id=uuid.uuid4(), title=title, description=about, duration_min=minutes,
            release_date=date.today() + timedelta(days=days), age_rating=age,
            genres=genres, languages=languages, formats=formats,
        )  # fmt: skip
        db.add(movie)
        await db.flush()
        credits = [("CAST", name, "Actor") for name in cast] + [("CREW", director, "Director")]
        for position, (kind, name, credited_as) in enumerate(credits):
            db.add(
                MovieCredit(
                    movie_id=movie.id, person_name=name, kind=kind,
                    credited_as=credited_as, position=position,
                )
            )  # fmt: skip
        added += 1
    return added


async def add_account(
    db: AsyncSession, email: str, password: str, name: str, role: Role
) -> uuid.UUID:
    login_id, _ = await find_or_create_login(email, password, name)
    await db.execute(
        insert(User).values(id=login_id, email=email, full_name=name).on_conflict_do_nothing()
    )
    await db.execute(insert(UserRole).values(user_id=login_id, role=role).on_conflict_do_nothing())
    return login_id


async def add_vendor(db: AsyncSession, user_id: uuid.UUID, name: str, status: str) -> uuid.UUID:
    await db.execute(
        insert(VendorProfile)
        .values(
            user_id=user_id, business_name=name,
            business_address="27 Beach Road, Chennai 600004", status=status,
        )
        .on_conflict_do_nothing(index_elements=["user_id"])
    )  # fmt: skip
    vendor_id = await db.scalar(select(VendorProfile.id).where(VendorProfile.user_id == user_id))
    assert vendor_id is not None
    return vendor_id


async def add_posters(db: AsyncSession) -> int:
    """Uploads the original artwork in scripts/posters for sample movies without a poster."""
    added = 0
    movies = select(Movie).where(Movie.created_by_vendor_id.is_(None), Movie.poster_path.is_(None))
    for movie in await db.scalars(movies):
        name = re.sub(r"[^a-z]+", "-", movie.title.lower())
        file = POSTERS / f"{name}.jpg"
        if file.exists():
            path = f"{movie.id}/{uuid.uuid4()}.jpg"
            bucket = get_settings().posters_bucket
            await get_storage().save(bucket, path, file.read_bytes(), "image/jpeg")
            movie.poster_path = path
            added += 1
    return added


async def add_theatre(db: AsyncSession, vendor_id: uuid.UUID, details: tuple) -> None:
    name, city, address, latitude, longitude, facilities, _ = details
    if await db.scalar(
        select(Theatre.id).where(Theatre.vendor_id == vendor_id, Theatre.name == name)
    ):
        return
    theatre = Theatre(
        id=uuid.uuid4(), vendor_id=vendor_id, name=name, address=address,
        city_id=await db.scalar(select(City.id).where(City.name == city)),
        latitude=latitude, longitude=longitude, facilities=facilities,
    )  # fmt: skip
    screen = Screen(
        id=uuid.uuid4(), theatre_id=theatre.id, name="Screen 1", screen_type="Standard",
        row_count=len(ROW_CATEGORIES), column_count=COLUMNS,
    )  # fmt: skip
    db.add(theatre)
    await db.flush()
    db.add(screen)
    await db.flush()
    for row, category in enumerate(ROW_CATEGORIES):
        for column in range(COLUMNS):
            db.add(
                Seat(
                    screen_id=screen.id, row_label=chr(65 + row), seat_number=column + 1,
                    grid_row=row, grid_col=column, category=category,
                )
            )  # fmt: skip
    await db.flush()


async def add_shows(db: AsyncSession, vendor_id: uuid.UUID) -> int:
    """Three shows a day for the coming week, in Indian time. Skips times already taken."""
    movies = list(
        await db.scalars(
            select(Movie)
            .where(Movie.created_by_vendor_id.is_(None), Movie.release_date <= date.today())
            .order_by(Movie.title)
        )
    )
    added = 0
    for number, (name, *_, percent) in enumerate(THEATRES):
        found = await db.execute(
            select(Theatre, Screen)
            .join(Screen)
            .where(Theatre.vendor_id == vendor_id, Theatre.name == name, Screen.name == "Screen 1")
        )
        theatre, screen = found.one_or_none() or (None, None)
        if theatre is None or not theatre.is_active:
            continue
        listed = [movies[(number * 2 + step) % len(movies)] for step in range(3)]
        for movie in listed:
            await db.execute(
                insert(TheatreMovie)
                .values(theatre_id=theatre.id, movie_id=movie.id)
                .on_conflict_do_nothing()
            )
        for day in range(1, 8):
            for hour, movie in zip((11, 15, 19), listed, strict=True):
                on = datetime.now(INDIA).date() + timedelta(days=day)
                starts = datetime.combine(on, time(hour), INDIA).astimezone(UTC)
                show_id = await db.scalar(
                    insert(Show)
                    .values(
                        id=uuid.uuid4(), movie_id=movie.id, screen_id=screen.id,
                        language=movie.languages[day % len(movie.languages)],
                        format=movie.formats[-1] if hour == 19 else "2D", starts_at=starts,
                        ends_at=starts + timedelta(minutes=movie.duration_min + 15),
                    )
                    .on_conflict_do_nothing()
                    .returning(Show.id)
                )  # fmt: skip
                if show_id is None:
                    continue
                added += 1
                for category, price in PRICES.items():
                    db.add(
                        ShowPrice(
                            show_id=show_id, category=category, price_paise=price * percent // 100
                        )
                    )
    return added


async def fill(password: str | None) -> None:
    """Adds whatever is missing. With a password, also the demo logins, theatres and shows."""
    created = await get_storage().ensure_buckets()
    print(f"File storage: {'created ' + ' and '.join(created) if created else 'ready'}")

    async with get_session_factory()() as db:
        await add_cities(db)
        added = await add_movies(db)
        posters = await add_posters(db)
        if password:
            await add_account(db, "customer@demo.example", password, "Demo Customer", Role.USER)
            vendor = await add_account(
                db, "vendor@demo.example", password, "Demo Vendor", Role.VENDOR
            )
            waiting = await add_account(
                db, "pending@demo.example", password, "Demo Applicant", Role.VENDOR
            )
            await add_vendor(db, waiting, "Coral Screens", VendorStatus.PENDING)
            vendor_id = await add_vendor(db, vendor, "Marigold Pictures", VendorStatus.APPROVED)
            for details in THEATRES:
                await add_theatre(db, vendor_id, details)
            print(f"Demo shows added: {await add_shows(db, vendor_id)}.")
        await db.commit()
    print(f"Cities: {len(CITIES)} ready. Movies added: {added}. Posters added: {posters}.")
    if password:
        print("Demo logins: customer@demo.example, vendor@demo.example, pending@demo.example")


async def main() -> None:
    parser = argparse.ArgumentParser(description="Add CineVerse sample data")
    parser.add_argument("--demo-accounts", action="store_true")
    args = parser.parse_args()
    password = None
    if args.demo_accounts:
        password = getpass.getpass("Choose one password for the demo logins (8 or more): ")
        if len(password) < 8:
            raise SystemExit("Use at least 8 characters.")
    await fill(password)
    await get_engine().dispose()


if __name__ == "__main__":
    asyncio.run(main())
