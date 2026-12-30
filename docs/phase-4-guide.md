# Phase 4 guide: browsing movies and theatres

Anyone can now choose a city, find movies, read about them, compare theatres and see showtimes and prices. Logged-in customers can leave reviews. Choosing seats comes in Phase 5 and booking in Phase 6, so a show's page currently stops at its prices.

If you haven't set the project up yet, do sections 1 to 4 of [phase-2-guide.md](phase-2-guide.md) first, then go to section 2 here.

## 1. Update from an earlier phase

There are no new packages, settings or database changes. Run the seed command again to add the sample posters, two more theatres and a new week of shows:

```powershell
cd backend
.venv\Scripts\Activate.ps1
python -m scripts.seed --demo-accounts
uvicorn app.main:app --reload
```

Use the same demo password as before. In a second window, run `npm run dev` in `web`.

Sample shows cover the next 7 days. When they run out, run the seed command again.

## 2. Check it by hand

You don't need to log in until the reviews.

| Do this | Expect |
| --- | --- |
| Open http://localhost:5173 and choose Chennai | Showing now, Best theatres in Chennai and Coming soon, with posters |
| Choose Pune at the top | A message that nothing is on sale there yet |
| Go back to Chennai, open **Movies**, search for `aravind` under **All movies** | Neon Chariot, because Aravind Bala directed it |
| Under **Showing now**, choose a language | Only movies with a show in that language in your city |
| Reload the page | The filters are still there |
| Open a movie, then **See showtimes** | Dates, then theatres with times, prices and seats left |
| Change **Sort theatres by** | The order changes when more than one theatre shows the movie |
| Open **Theatres**, then **Use my location**, and allow it | Distances from you. If you're over 100 km away, it says so and uses the city centre |
| Block the location instead | Distances from the city centre, with a message |
| Log in as `customer@demo.example` and rate a movie | Your review appears with your first name only |
| Rate it again | It replaces the first one |
| Open a theatre's page as that customer | It says you can review after going to a show there |
| As the demo vendor, close sales for a show | The show says Sales closed for customers |
| As the vendor, change a price | Customers see the new price after refreshing |
| As the admin, suspend the demo vendor | Its theatres and shows disappear for customers. Reactivate it to bring them back |

To test trailers, log in as a vendor, add a movie with a YouTube link, then open that movie as a visitor under **All movies**. The sample movies are invented, so they have no trailers.

## 3. Automatic tests

The commands are in section 6 of the Phase 2 guide.

| Command | Expect |
| --- | --- |
| `npm test` in `web` | 20 passed |
| `pytest` in `backend`, with the test database running | 310 passed, 8 skipped |
| `npm run test:e2e` in `web`, with both servers running and the demo data added | 28 passed |

## 4. How the best theatres are chosen

`backend/app/services/ranking.py` gives each theatre a score out of 100:

| Part | Points | Full points when |
| --- | --- | --- |
| Distance | 40 | It is right next to you. Half at 5 km |
| Reviews | 25 | It has many 5-star reviews |
| Shows to choose from | 20 | It has 10 or more |
| Price | 10 | It has the cheapest ticket in the list |
| Seats left | 5 | Nothing has sold yet |

- Only shows that can still be booked count, over the next 7 days.
- Every theatre starts with five imaginary 3.5-star reviews. That stops one 5-star review from beating fifty good ones.
- Distance is a straight line, not the route by road.
- Each result says why it is there, for example "2.1 km away, 3 movies, tickets from ₹120".

**Your location is private.** The browser asks first. The website rounds it to about 100 metres and keeps it only while the page is open. The backend uses it for that answer, and doesn't save or log it.

## 5. How the other important parts work

- **What customers can see** (`backend/app/services/discovery.py`): one rule, `VISIBLE_THEATRE`, is used by every page. A theatre must be open and its vendor approved.
- **Prices**: always read from the vendor's own prices, for the seat types the screen really has. The website never works out a price itself.
- **Seats left**: the screen's seats minus confirmed bookings.
- **Dates**: days follow the Indian calendar, so a show at 00:15 is listed on the right day.
- **Reviews** (`backend/app/api/v1/reviews.py`): only customers can review, so vendors can't rate themselves. Each person has one review for each movie and theatre. Theatre reviews need a past booking there.
- **Trailers**: nothing loads from YouTube until someone presses Watch trailer.

## 6. Endpoints added

| Endpoint | Use |
| --- | --- |
| `GET /movies`, `GET /movies/{id}` | Search, filter and read about movies |
| `GET /movies/{id}/shows` | Theatres and times in a city on a date |
| `GET /theatres`, `GET /theatres/{id}`, `GET /theatres/{id}/shows` | Theatre list, details and times |
| `GET /theatres/recommended` | Best theatres near a position or city centre |
| `GET /shows/{id}` | One show, with prices and seats left |
| `GET, POST /movies/{id}/reviews`, `GET, POST /theatres/{id}/reviews` | Read and leave reviews |
| `GET, DELETE /movies/{id}/my-review`, and the same for theatres | Your own review |

## 7. If something goes wrong

| Problem | Fix |
| --- | --- |
| "Nothing is on sale" in every city | The sample shows have passed. Run the seed command again with `--demo-accounts` |
| Movies have title cards instead of posters | Run the seed command again. Vendors' movies show a title card until a poster is uploaded |
| The location button always fails | Allow location for `localhost` in the browser's site settings |
