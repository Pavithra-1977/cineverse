# Phase 7 guide: dashboards, monitoring and reported problems

Vendors can now see their bookings and sales. Administrators can watch the whole platform, correct shared movie details and answer reported problems.

If you haven't set the project up yet, do sections 1 to 4 of [phase-2-guide.md](phase-2-guide.md) first, then go to section 2 here.

## 1. Update from an earlier phase

There are no new packages or settings. If you skipped Phase 6, its database change is applied here too.

```powershell
cd backend
.venv\Scripts\Activate.ps1
alembic upgrade head
uvicorn app.main:app --reload
```

In a second window:

```powershell
cd web
npm install
npm run dev
```

## 2. Check it by hand

Use two browsers, or one normal and one private window. First, book a few seats as `customer@demo.example`, and cancel one of the bookings.

As `vendor@demo.example`:

| Do this | Expect |
| --- | --- |
| Open the dashboard | Totals, the next five shows and the latest bookings |
| Open **Bookings** | Your bookings, with the customer's name but no email or phone number |
| Search for a booking ID | Only that booking |
| Open a show and press **See the bookings** | Only that show's bookings |
| Open **Sales** | Revenue, tickets, bookings, cancelled bookings and one column a day |
| Point at a column, or press Tab to reach the chart and use the arrow keys | That day's figures above the chart |
| Press **Show as a table** | The same figures as text |
| Add up the days, the movies and the seat types | Each adds up to the ticket revenue at the top |
| As the customer, cancel a booking, then reload **Sales** | The revenue drops by its ticket price, and the cancelled count goes up by one |

As a customer, open **Report a problem** at the bottom of any page and send a report. Then as the administrator:

| Do this | Expect |
| --- | --- |
| Open the dashboard | The number of waiting applications and reports, and sales across the platform |
| Open **Theatres**, **Shows** and **Bookings** | Everything on the platform, with search |
| Open **Movies**, then a movie, and correct its description | The public movie page shows the correction |
| Open **Reports**, then the report. Choose **Resolved**, write a reply and save | The customer sees the reply on their **Report a problem** page |
| Open **Activity** | Who approved, suspended, cancelled or resolved what, and when |
| As a customer or vendor, open `/admin/bookings` | You are sent back to your own home page |

## 3. Automatic tests

The commands are in section 6 of the Phase 2 guide.

| Command | Expect |
| --- | --- |
| `npm test` in `web` | 20 passed |
| `pytest` in `backend`, with the test database running | 310 passed, 8 skipped |
| `pytest` with Redis too, as in section 3 of the [Phase 5 guide](phase-5-guide.md) | 318 passed |
| `npm run test:e2e` in `web`, with both servers running and the demo data added | 28 passed |

Two browser tests log in as the demo vendor. Without `E2E_DEMO_PASSWORD` they are skipped, so you see 26 passed and 2 skipped.

## 4. How the figures are worked out

Everything is counted from the booking records each time (`backend/app/services/reports.py`). No separate totals are stored, so they can't drift apart.

- **Revenue** is the ticket price of confirmed bookings. It leaves out the convenience fee and tax.
- **The day** is when the booking was paid, in Indian time.
- **Cancelled bookings** leave the revenue completely. They are counted separately, on the day they were first paid.
- **Unpaid bookings** never appear. They were never sales.
- **A vendor's figures** cover only their own theatres. Asking for someone else's theatre or show gives "not found".

## 5. How the other important parts work

- **Privacy**: vendors see a customer's name and seats. Administrators also see the email. Nobody but the customer can see the ticket's QR code.
- **Shared movies**: several vendors can show the same movie, so a correction appears everywhere. The backend refuses a correction that would break scheduled shows, such as a new running time.
- **Activity**: entries are only ever added. No page or endpoint changes them.
- **Reports**: five an hour for each person. The reporter can read the reply but can't change the status.
- **Suspended vendors** lose these pages at once, because the backend checks their status on every request.

## 6. Endpoints added

| Endpoint | Who | Use |
| --- | --- | --- |
| `GET /vendor/bookings` | Approved vendor | Own bookings, with search, status and show filters |
| `GET /vendor/analytics?days=30` | Approved vendor | Own sales for 7, 30 or 90 days, for all theatres or one |
| `POST /issues`, `GET /me/issues` | Anyone logged in | Report a problem and read replies |
| `GET /admin/analytics` | Administrator | Sales across the platform |
| `GET /admin/theatres`, `/admin/movies`, `/admin/shows`, `/admin/bookings` | Administrator | Monitoring |
| `GET, PATCH /admin/movies/{id}` | Administrator | Correct shared movie details |
| `GET /admin/issues`, `GET, PATCH /admin/issues/{id}` | Administrator | Handle reports |
| `GET /admin/activity` | Administrator | The record of decisions |

`GET /vendor/dashboard` now also returns upcoming shows and recent bookings.

## 7. If something goes wrong

| Problem | Fix |
| --- | --- |
| Sales are empty | Book some seats as a customer first. The sample data has shows but no bookings |
| A new booking isn't listed | Reload the page. These lists don't update live |
| "Upcoming shows still use Tamil" when correcting a movie | Keep that language, or wait until those shows are over |
| Browser tests skip the vendor test | Set `$env:E2E_DEMO_PASSWORD` to the password you chose for the demo logins |
