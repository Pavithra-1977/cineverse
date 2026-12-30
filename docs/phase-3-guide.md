# Phase 3 guide: vendor tools

An approved vendor can now add theatres, screens and seats, add movies with posters, and publish shows with prices. Customers can see them from Phase 4 and book them from Phase 6.

If you haven't set the project up yet, do sections 1 to 4 of [phase-2-guide.md](phase-2-guide.md) first. They already include everything below, so you can go straight to section 2.

## 1. Update from Phase 2

Your two `.env` files stay as they are. There are no new packages, settings or database changes. Posters need a storage area, so run the seed command once more. It is safe to repeat.

```powershell
cd backend
.venv\Scripts\Activate.ps1
python -m scripts.seed
uvicorn app.main:app --reload
```

Expected: "File storage: created posters". In a second window:

```powershell
cd web
npm run dev
```

## 2. Check it by hand

Log in as `vendor@demo.example`, or any vendor you have approved.

| Do this | Expect |
| --- | --- |
| **Theatres > Add theatre**, with latitude and longitude swapped | A message saying how far that position is from the city |
| Correct them and add the theatre | The theatre's own page opens |
| Add a screen, then **Arrange seats**, 8 rows and 13 across | 96 seats with an aisle down the middle |
| Select a seat, then select it again | It becomes a gap, then a seat. The numbers in that row adjust |
| Change a row to Platinum and leave without saving | You are asked whether to leave |
| Save the seats and reload | The layout is the same |
| **Movies > Add movie**, then upload a JPG as the poster | The poster appears |
| Upload a PDF renamed to `.jpg` | It is refused |
| On the theatre page, find that movie and add it | It is listed under Movies showing here |
| **Schedule a show**, fill in a time and prices, and publish | The show page says On sale |
| Schedule another show on that screen 30 minutes later | Refused, naming the show it overlaps |
| Change a price | "Prices saved." |
| **Close sales**, then **Reopen sales** | The label changes each time |
| **Cancel show** | It says Cancelled and can no longer be edited |
| Copy a show's address, then open it as a different vendor | "Show not found." |

## 3. Automatic tests

The commands are the same as in section 6 of the Phase 2 guide.

| Command | Expect |
| --- | --- |
| `npm test` in `web` | 20 passed |
| `pytest` in `backend`, with the test database running | 310 passed, 8 skipped |
| `npm run test:e2e` in `web`, with both servers running | 28 passed |

`tests/test_shows.py` has the most important one: a vendor tries all 16 actions that name another vendor's theatre, screen, movie or show, and every one is refused.

## 4. How the important parts work

- **Keeping vendors apart** (`backend/app/services/owned.py`): every theatre, screen and show is looked up together with the vendor's own id. Someone else's record gives the same "not found" as one that doesn't exist.
- **Shared movies** (`backend/app/api/v1/vendor_movies.py`): all vendors use one movie list, so a movie has one page however many theatres show it. Only the vendor who added a movie can edit it. Edits that would break someone's upcoming show are refused.
- **Seat layout** (`web/src/features/vendor/layout.ts` and `LayoutPage.tsx`): each row is a list of seats and gaps. The backend turns it into one database row for each seat, which is what customers will book. Once a screen has any booking, its layout is locked.
- **No overlapping shows** (`backend/app/services/shows.py`): a show takes the movie's running time plus 15 minutes for cleaning. The code checks for overlaps to give a clear message, and the database has its own rule, so simultaneous requests can't get past it.
- **Repeating shows**: up to 14 days at once. If any day overlaps, none are created.
- **Prices**: every seat type on the screen needs a price. Money is stored in whole paise, so there are no rounding errors. A booking keeps the price it was made at.
- **Cancelling**: the show, its bookings and their simulated refunds are saved together or not at all.
- **Posters**: they are public, because every visitor sees them. Vendor documents stay private in a separate area.
- **Times**: vendors always enter Indian time. The database stores UTC.

## 5. Endpoints added

All are under `/api/v1`, and you can try them at http://localhost:8000/docs.

| Endpoint | Use |
| --- | --- |
| `GET /options` | Lists of genres, languages, formats, ratings and facilities |
| `GET, POST /vendor/theatres` and `GET, PATCH /vendor/theatres/{id}` | List, add, read, edit, close |
| `PUT, DELETE /vendor/theatres/{id}/movies/{movie_id}` | Add or remove a movie at a theatre |
| `POST /vendor/theatres/{id}/screens` and `GET, PATCH /vendor/screens/{id}` | Add, read, edit |
| `PUT /vendor/screens/{id}/layout` | Save the seats |
| `GET, POST /vendor/movies`, `GET, PUT /vendor/movies/{id}`, `POST /vendor/movies/{id}/poster` | Search, add, read, edit, upload a poster |
| `GET, POST /vendor/shows` and `GET, PATCH /vendor/shows/{id}` | List, schedule, read, edit |
| `PUT /vendor/shows/{id}/prices`, `PATCH .../availability`, `POST .../cancel` | Prices, open or close sales, cancel |

## 6. If something goes wrong

| Message | Fix |
| --- | --- |
| "File storage is unavailable" when uploading a poster | Run `python -m scripts.seed` again |
| "Set up this screen's seats before scheduling shows" | Arrange and save the screen's seats first |
| "Upcoming shows here have no price for…" | You used a new seat type. Cancel those shows first, or keep to the same types |
| "This screen has bookings, so its seats can't change" | Add a new screen instead |
