# Phase 9 guide: polish, speed and security

Nothing new to buy or sign up for. The site now loads faster, handles more visitors, explains slow and broken connections, works better with a keyboard or screen reader, and refuses more kinds of misuse.

If you haven't set the project up yet, do sections 1 to 4 of [phase-2-guide.md](phase-2-guide.md) first, then go to section 2 here.

## 1. Update from an earlier phase

One website package was swapped for a smaller one. The database hasn't changed since Phase 6.

```powershell
cd backend
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload
```

In a second window:

```powershell
cd web
npm install
npm run build
npm run preview
```

`npm run preview` shows the finished site as visitors get it, with the same browser safety rules as Vercel. It uses the same address as `npm run dev`, http://localhost:5173, so stop one before starting the other. Keep using `npm run dev` while you change code.

## 2. Check it by hand

| Do this | Expect |
| --- | --- |
| Open the home page and press Tab a few times | **Skip to content** appears first, then every link shows a clear outline |
| Go from one page to another | The browser tab shows the page's name, and the next Tab press starts in the new page |
| Turn off Wi-Fi | "You're offline" at the top. It goes away when you reconnect |
| Stop the backend and open Movies | "That didn't load", with **Try again** |
| Start the backend and press **Try again** | The movies appear |
| Press F12 in Chrome, open **Network**, choose **3G** and reload | Grey poster shapes first, then posters in the same places. Nothing jumps. If an answer takes long, a message says the server may be waking up |
| Turn on **Reduce motion** in your system settings and reload | Animations stop |
| Open the site on a phone | The menu takes three short rows, and posters aren't cut off |

To see the backend's safety headers:

```powershell
curl.exe -s -D - -o NUL http://localhost:8000/api/v1/cities
```

Expect `x-content-type-options: nosniff`, `referrer-policy: no-referrer`, `content-security-policy: default-src 'none'; frame-ancestors 'none'` and `cache-control: no-store`.

## 3. Automatic tests

The commands are in section 6 of the Phase 2 guide.

| Command | Expect |
| --- | --- |
| `npm test` in `web` | 23 passed |
| `pytest` in `backend`, with the test database running | 318 passed, 9 skipped |
| `pytest` with Redis too, as in section 3 of the [Phase 5 guide](phase-5-guide.md) | 327 passed |
| `npm run test:e2e` in `web`, with both servers running and the demo data added | 37 passed |

Run the browser tests against `npm run preview` to test the finished site too.

## 4. Load test

This pretends to be 50 visitors reading pages and watching a live seat map. It only reads, so it changes no data. Run it on your own computer, never against the public site.

1. Add `REQUESTS_PER_MINUTE=1000000` to `backend\.env` and restart the backend. Otherwise it rightly refuses most of the requests.
2. In `backend`, run `python -m scripts.load_test --visitors 50 --seconds 20`.
3. Expect "Problems: none".
4. Remove the line from `.env` and restart.

Middle answer times, measured on the computer used to build this phase:

| Page | Before | After |
| --- | --- | --- |
| Movie list | 185 ms | 17 ms |
| Movie | 180 ms | 17 ms |
| Best theatres | about 195 ms | 17 ms |
| Showtimes | about 195 ms | 118 ms |
| Seat map | about 195 ms | 110 ms |
| Requests answered each second | 204 | 432 |

Yours will differ. Render's free plan is much slower than a normal computer, so expect less there.

## 5. Website speed

Home page on a pretend slow phone (1.6 Mbit/s, processor slowed four times):

| Measure | Phase 8 | Phase 9 |
| --- | --- | --- |
| First thing on screen | 1.7 s | 1.4 s |
| Largest picture or text on screen | 3.6 s | 3.2 s |
| How much the page jumps (good is under 0.1) | 0.58 to 0.80 | 0 |
| Downloaded | 644 KB | 488 KB |

Pages other than the home page are now downloaded when first opened. Only the login part of the Supabase package is included, and loading shapes match what replaces them.

## 6. Security review

Every endpoint was checked against the rules in the plan. These tests run each time:

| Risk | What protects it |
| --- | --- |
| Using a page meant for another role | The backend checks the role on every request. A test calls every vendor and admin endpoint as the wrong role |
| An endpoint left open by mistake | A test lists every address that works without a login, and fails if a new one appears |
| Changing your own role | The role comes from the database, never from the browser or the login token |
| Seeing or cancelling someone else's booking | Ownership is checked for each booking. Others get "not found" |
| Two people buying one seat | A database rule. 50 payments at once give one booking |
| Paying late or changing the price | The backend checks the time and works out the price itself |
| Too many requests | Limits for each visitor, and stricter ones for costly actions |

New in this phase:

- **Safety headers** on the backend and website. They stop the site being shown inside another page, and stop code from other addresses running in it.
- **Large requests are refused before they are read**: 256 KB normally, about 3 MB for a poster and about 26 MB for vendor documents.
- **Personal answers are never stored** by browsers or anything in between.
- **Known faults in packages**: `npm audit` and `pip-audit` found none on 30 December 2026. Run `npm audit` in `web` again before a public launch.

This was a review by the builder, not an independent security audit. Get one before using anything like this with real customers.

## 7. How answers are kept

Cities, movie lists, movie pages and best theatres are kept for up to a minute, in Redis or in the backend's own memory. The main file is `backend/app/services/cache.py`.

- A change by a vendor or administrator, a review or a booking clears them at once.
- Seat maps, showtimes, bookings and anything about one person are never kept.
- Best theatres sorted by your position are never kept, so your position isn't stored.

## 8. Limits to know about

- Accessibility was checked with an automatic tool and keyboard tests. No one has tried the site with a screen reader yet.
- The offline message appears, but the site can't be opened from nothing without a connection.
- Speeds were measured on one computer, not on Render, Vercel or a real phone.
- The website's rules allow connections to any secure address, because the Render and Supabase addresses differ for each project. To tighten them, name both in `connect-src` in `web/vercel.json`, once with `https://` and once with `wss://`.

## 9. If something goes wrong

| Problem | Fix |
| --- | --- |
| `Failed to resolve import "@supabase/auth-js"` | Run `npm install` in `web` |
| `Port 5173 is already in use` | Stop `npm run dev` before `npm run preview` |
| The preview shows old pages | Run `npm run build` again |
| "This page stopped working" right after an update | Press **Reload**. The browser had the older version open |
| "Too many requests" in the load test | Do step 1 of section 4 |
