# Phase 5 guide: choosing and holding seats

Customers can now open a show's seat map, choose seats or ask for the best ones, and hold them for five minutes. Everyone looking at the same show sees seats change as it happens. Paying for held seats is covered in the [Phase 6 guide](phase-6-guide.md).

If you haven't set the project up yet, do sections 1 to 4 of [phase-2-guide.md](phase-2-guide.md) first, then go to section 2 here.

## 1. Update from an earlier phase

There are no new packages, required settings or database changes. If your sample shows have passed, the seed command adds a new week:

```powershell
cd backend
.venv\Scripts\Activate.ps1
python -m scripts.seed --demo-accounts
uvicorn app.main:app --reload
```

In a second window, run `npm run dev` in `web`.

You don't need Redis on your own computer. With `REDIS_URL` empty, holds are kept in the backend's memory, so restarting the backend clears them. The online release uses Upstash Redis.

## 2. Check it by hand

Use two different browsers, or one normal and one private window, so you can be two customers. Log in as `customer@demo.example` in the first and create a new account in the second.

| Do this | Expect |
| --- | --- |
| Open a movie, **See showtimes**, a time, then **Choose seats** | The hall with the screen at the top, prices by colour, and what each look means |
| Open the same address in the second browser | The same map |
| Select a few seats | They turn cream with a green outline, and the total updates |
| Select an eleventh seat | "You can choose up to 10 seats." |
| Choose 2 seats and press **Suggest the best seats** | Two seats together, and a sentence saying why |
| Choose a seat type first | Only seats of that type are suggested |
| In the second browser, select one of the first customer's seats, but don't hold it | It is selected there too, because nobody has held it yet |
| In the first browser, press **Hold for 5 minutes** | A countdown from 5:00. In the second browser those seats turn striped at once, with "was just taken by someone else" |
| Reload the first browser | The hold is still there, with the time already used |
| Press **Change seats** | The seats become free in the second browser at once |
| Hold seats again and wait five minutes | A message that the time ended, and the seats become free in both browsers |
| Choose seats while logged out, then press **Log in to hold these seats** | After logging in you come back to the same seats |
| Stop the backend while the map is open | "Live updates are reconnecting". Start it again and the message goes away |
| As the vendor, change this show's prices while a customer has the map open | The customer's prices update by themselves |

To see a hold run out sooner, add `HOLD_SECONDS=20` to `backend\.env` and restart the backend. Remove it afterwards.

## 3. Automatic tests

The commands are in section 6 of the Phase 2 guide.

| Command | Expect |
| --- | --- |
| `npm test` in `web` | 23 passed |
| `pytest` in `backend`, with the test database running | 318 passed, 9 skipped |
| `npm run test:e2e` in `web`, with both servers running and the demo data added | 37 passed |

The 8 skipped tests check holds and live updates against a real Redis. To run them too:

```powershell
docker compose up -d test-db redis
cd backend
$env:TEST_REDIS_URL = "redis://127.0.0.1:6379/0"
pytest
```

Expect 327 passed.

## 4. How two people can't get the same seat

1. **Choosing** a seat happens only in your browser. It reserves nothing.
2. **Holding** asks the backend for all your seats at once (`backend/app/services/holds.py`). In Redis this is one script, and Redis lets nothing else run in the middle of it. If anyone has even one of those seats, you get none of them and a clear message.
3. **Booked seats** are read from PostgreSQL before and after the hold, in case someone finishes booking in between.
4. **The database rule** from Phase 2 has the last word: it refuses a second confirmed booking of a seat, whatever the rest of the code does.

If Redis is set up but stops working, holding seats stops too, with a message. Guessing could give two people one seat.

## 5. How the best seats are chosen

`backend/app/services/best_seats.py` compares every free seat:

- **Middle**: the nearer to the centre of the hall, the better.
- **Distance from the screen**: the best row is two-thirds of the way back.
- **Together**: groups sit side by side, and an aisle counts as a break. A group is split only when no block is long enough, and then nobody is left alone if that can be avoided.
- **Price**: when two choices are equally good, the cheaper one wins.

The sentence under the button describes the seats honestly, for example "a little to the left of the middle". A suggestion holds nothing, and you can still choose any other seats.

## 6. How the other important parts work

- **Live updates** (`backend/app/services/live.py`): each show being viewed has one "room". When something changes, the room reads the real state again and sends only the differences. It also wakes up exactly when a hold ends.
- **Reconnecting** (`web/src/features/seats/useLiveSeats.ts`): the first message always holds the full state, so nothing is missed after a lost connection.
- **Prices**: the total you see while choosing uses the vendor's prices. The backend works out its own total when you hold.
- **Privacy**: others see that a seat is being booked, never by whom.
- **Rules in the backend**: only logged-in customers can hold, up to 10 seats a show, and at most 30 tries in 10 minutes. You can release only your own hold.
- **Keyboard and screen readers**: Tab enters the map, arrow keys move between seats, and Enter selects. Every seat says its row, number, type, price and state.

## 7. Endpoints added

| Endpoint | Use |
| --- | --- |
| `GET /shows/{id}/seats` | The hall, with prices and each seat's state |
| `GET /shows/{id}/best-seats?count=2&category=GOLD` | A suggestion with its reason. The seat type is optional |
| `POST /shows/{id}/holds` | Hold seats for five minutes, replacing your earlier hold on this show without adding time |
| `GET, DELETE /shows/{id}/holds/mine` | See or release your hold |
| `WebSocket /ws/shows/{id}` | Live seat changes |

## 8. Settings added

Both are optional, in `backend\.env`:

| Setting | Default |
| --- | --- |
| `HOLD_SECONDS` | 300 |
| `MAX_SEATS_PER_BOOKING` | 10 |

## 9. If something goes wrong

| Problem | Fix |
| --- | --- |
| "Live updates are reconnecting" never goes away | Check the backend is running, and that `CORS_ORIGINS` in `backend\.env` matches the website's address exactly |
| "Only customer accounts can book seats" | You are logged in as a vendor or administrator. Use a customer account |
| Your hold disappeared after changing backend code | The backend restarted, and without Redis holds are kept in memory |
| "Choosing seats is unavailable" | `REDIS_URL` is set but Redis can't be reached. Empty it on your own computer |
