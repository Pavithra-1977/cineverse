# Phase 6 guide: booking, tickets and going online

Customers can now book from start to finish: seats, summary, simulated payment, QR ticket, history and cancellation. The project also has the files needed to put it online.

**No real money is ever involved.** There are no card fields and no payment company behind it.

If you haven't set the project up yet, do sections 1 to 4 of [phase-2-guide.md](phase-2-guide.md) first, then go to section 2 here.

## 1. Update from an earlier phase

This phase adds one database change and one website package.

```powershell
cd backend
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
alembic upgrade head
python -m scripts.seed --demo-accounts
uvicorn app.main:app --reload
```

In a second window:

```powershell
cd web
npm install
npm run dev
```

The seed command is only needed if your sample shows have passed.

## 2. Check it by hand

Log in as `customer@demo.example`. Keep a second browser open on the same seat map, logged in as another customer.

| Do this | Expect |
| --- | --- |
| Hold two seats and press **Continue to payment** | A summary with the ticket price, fee, tax and total, and the same countdown |
| Press **Try a failed payment** | "The simulated payment failed." Your seats stay held and the countdown continues |
| Press **Pay** | "You're booked", a booking ID and a QR code. In the second browser the seats change to booked |
| Scan the QR code with a phone | Text starting with `CINEVERSE:` and a random code, with no personal details |
| Press **Download ticket** | A picture with the movie, time, seats and QR code |
| Open **My bookings** | The booking is under Upcoming |
| Copy the ticket's address into the second browser | The other customer can't see it |
| Press **Cancel booking** and confirm | A simulated refund of the ticket price. The seats are free again in the second browser |
| Open **Past and cancelled** | The cancelled booking, with no QR code |
| Book a show that starts in less than two hours, if there is one | Booking works, but there is no cancel button |
| Hold seats, continue to payment, then wait five minutes | "Your seats were released", with nothing charged |

To see time run out sooner, add `HOLD_SECONDS=20` to `backend\.env` and restart the backend. Remove it afterwards.

## 3. Automatic tests

The commands are in section 6 of the Phase 2 guide.

| Command | Expect |
| --- | --- |
| `npm test` in `web` | 23 passed |
| `pytest` in `backend`, with the test database running | 318 passed, 9 skipped |
| `pytest` with Redis too, as in section 3 of the [Phase 5 guide](phase-5-guide.md) | 327 passed |
| `npm run test:e2e` in `web`, with both servers running and the demo data added | 37 passed |

One backend test makes 50 people pay for the same seat at the same moment, and checks that exactly one gets it. One browser test makes a booking using only the keyboard.

## 4. Put it online

You need free accounts on GitHub, Upstash, Render and Vercel, as well as your Supabase project. Enter keys and passwords only on those websites. Never put them in GitHub or in chat.

### 4.1 Code on GitHub

Render builds the backend from a Git repository. Create a **private** repository and upload the project to it. The `.gitignore` file keeps `.env`, `.venv` and `node_modules` out when you use Git. If you upload through the GitHub website instead, leave those out yourself.

### 4.2 Redis on Upstash

Render's own free **Key Value** store in the same region works too. Then `REDIS_URL` is its internal address, which starts with `redis://`.

1. At [console.upstash.com](https://console.upstash.com), create a Redis database in Mumbai or Singapore, whichever is offered.
2. Copy the connection address that starts with `rediss://`. That is `REDIS_URL`.

### 4.3 Backend on Render

1. At [dashboard.render.com](https://dashboard.render.com), choose **New > Blueprint** and connect the repository. Render reads `render.yaml`.
2. Fill in what it asks for:

| Setting | Value |
| --- | --- |
| `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_SECRET_KEY` | The same as in `backend\.env` |
| `REDIS_URL` | From Upstash |
| `CORS_ORIGINS` | `https://example.com` for now. You change it in step 4.5 |
| `DEMO_PASSWORD` | One password for the demo logins, 8 characters or more. It also adds theatres and shows. Leave it empty for no demo logins |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | The first administrator's login, if there is none yet |
| `ANTHROPIC_API_KEY` | Leave it empty, or see the [Phase 8 guide](phase-8-guide.md) to turn the chatbot on |

3. When it is live, open its address followed by `/api/v1/health`. Expect `{"status":"ok"}`.

Each time the backend starts, it applies database changes and adds any missing sample data, including shows for the coming week.

### 4.4 Website on Vercel

1. At [vercel.com/new](https://vercel.com/new), import the same repository and set **Root Directory** to `web`.
2. Add these environment variables, then deploy:

| Setting | Value |
| --- | --- |
| `VITE_API_URL` | The Render address, with no `/` at the end |
| `VITE_SUPABASE_URL` | The same as in `web\.env` |
| `VITE_SUPABASE_PUBLISHABLE_KEY` | The same as in `web\.env`. Use the publishable key, never the secret one |

### 4.5 Connect the two

1. In Render, open the service's **Environment** page. Set `CORS_ORIGINS` to the Vercel address, such as `https://cineverse-yourname.vercel.app`, with no `/` at the end, and save.
2. In Supabase, open **Authentication > URL Configuration**. Set the Site URL to the Vercel address, and add that address followed by `/**` to the redirect URLs. Keep the localhost one for your own computer.
3. Choose how sign-up emails work. Supabase's built-in email reaches only your own project team. For a demo, leave **Confirm email** off. Anyone can then sign up with an address that isn't theirs, and password reset emails won't reach visitors. To allow both properly, add your own email sender under **Authentication > Emails > SMTP Settings** and turn **Confirm email** on.

### 4.6 Check the public site

Do section 2 again on the Vercel address, once on a computer and once on a phone. Also:

| Do this | Expect |
| --- | --- |
| Reload the page on `/bookings` | The same page, not a 404 |
| Open a seat map on the phone and the computer | A hold on one appears on the other at once |

Don't run the browser tests against the public site, because they create many accounts.

### 4.7 What the free plans mean

- **Render** puts the backend to sleep after 15 minutes without visitors, and the next visit takes about a minute. Open the site shortly before you present it.
- **Supabase** pauses a project after about a week with little use. Resume it in the dashboard.
- **Sample shows** cover one week. If `DEMO_PASSWORD` is set, the next week is filled in whenever the backend starts.
- Your computer and the public site share one database if both use the same Supabase project. That is fine for a demo. Use a second Supabase project if you want to experiment safely.

Limits can change, so check [Render](https://render.com/docs/free), [Supabase](https://supabase.com/pricing) and [Upstash](https://upstash.com/pricing/redis).

## 5. How a booking works

1. **Continue to payment** makes an unpaid booking from the seats you hold. The backend reads the seats and prices itself, so changing the page can't change the price.
2. **Paying** locks the show and the booking in the database, then checks the owner, the time left, the hold and that the seats are unsold. The payment and the booking are saved together or not at all.
3. **The database rule** refuses a second confirmed booking of a seat even if every other check failed.
4. **Pressing pay twice** is safe. Each try carries a request key, and the same key returns the same result.
5. **An unpaid booking** ends when the hold ends. Nothing is charged.

The fee is 5% of the tickets, and tax is 18% of the fee. These are demo figures, not tax advice. A cancelled booking refunds the ticket price, not the fee or its tax.

The main files are `backend/app/services/bookings.py` and `web/src/features/bookings`.

## 6. Endpoints added

Each one works only for the customer who owns the booking.

| Endpoint | Use |
| --- | --- |
| `POST /bookings` | Turn your held seats into an unpaid booking |
| `POST /bookings/{id}/pay` | Simulated payment, with `success` or `failure` |
| `GET /me/bookings?when=upcoming` | Your upcoming or past bookings, 10 a page |
| `GET /bookings/{id}` | One booking |
| `GET /bookings/{id}/ticket` | The text inside the QR code, for confirmed bookings only |
| `POST /bookings/{id}/cancel` | Cancel, up to two hours before the show |

## 7. Settings added

All are optional, in `backend\.env`:

| Setting | Default |
| --- | --- |
| `CONVENIENCE_FEE_PERCENT` | 5 |
| `TAX_PERCENT` | 18 |
| `CANCEL_UNTIL_HOURS` | 2 |

With `ENVIRONMENT=production`, the backend refuses to start without `REDIS_URL`, or if `CORS_ORIGINS` names localhost or `*`.

## 8. If something goes wrong

| Problem | Fix |
| --- | --- |
| An error naming `expires_at` | Run `alembic upgrade head` |
| Render stops with "REDIS_URL is needed in production" | Add `REDIS_URL` on the service's Environment page |
| The public site says "We couldn't reach CineVerse" | Wait a minute in case Render is waking up. Then check `VITE_API_URL` in Vercel and `CORS_ORIGINS` in Render. After changing a Vercel variable, deploy again |
| Render can't connect to the database | Use the **Session pooler** address from Supabase, not the direct one |
| Logging in online sends you to localhost | Set the Site URL in Supabase, as in step 4.5 |
