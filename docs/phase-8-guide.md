# Phase 8 guide: movie suggestions and the chatbot

Customers now get movie suggestions that say why, and can ask a chatbot about movies, theatres, show times, prices and seats.

Suggestions work straight away and cost nothing. The chatbot stays off until you add a Claude API key, which is paid for by use.

If you haven't set the project up yet, do sections 1 to 4 of [phase-2-guide.md](phase-2-guide.md) first, then go to section 2 here.

## 1. Update from an earlier phase

There is one new backend package, `anthropic`. The database hasn't changed since Phase 6.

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
npm run dev
```

## 2. Check the suggestions

Register a new customer and choose Chennai.

| Do this | Expect |
| --- | --- |
| Open the home page | **New in Chennai**, or **Top rated in Chennai** once movies there have reviews |
| Press **Choose what you like**, tick **Thriller** and **Tamil**, and save | "Saved. Your suggestions are updated." |
| Go back to the home page | **Suggested for you**, starting with thrillers. Each movie says why, such as "Because you like Thriller" |
| Book one of those movies and return to the home page | That movie is gone. Others may now say "and booked one Tamil movie" |
| Cancel the booking and reload | The movie is suggested again |
| Choose another city | Only movies someone can still book in that city |
| Log out | No suggestions. They are only for customers |

## 3. Turn the chatbot on

1. Create an account at [platform.claude.com](https://platform.claude.com), add a little credit, and set a monthly spending limit.
2. Create an API key.
3. In `backend\.env`, add these lines, with your key in the first one:

   ```
   ANTHROPIC_API_KEY=your-key
   CHAT_MODEL=claude-opus-5-6
   ```

4. Restart the backend.

Never put the key in `web\.env`, in GitHub or in a chat message. Anyone who has it can spend your credit.

### Choose a model

This command asks seven set questions and prints each answer, its speed and its rough cost. Run it once for each model and compare.

```powershell
python -m scripts.try_chatbot --city Chennai --model claude-opus-5-6
python -m scripts.try_chatbot --city Chennai --model claude-haiku-5-5
```

| Model | Price for a million tokens read / written | Rough cost of one question |
| --- | --- | --- |
| `claude-opus-5-6` | $4 / $20 | 2 to 4 cents |
| `claude-haiku-5-5` | $0.10 / $0.50 | Under a tenth of a cent |

The cost for one question is an estimate, and the command shows the real figure. Prices are from December 2026. Put the model you prefer in `CHAT_MODEL`.

Claude Opus 5.6 only works on accounts where Anthropic may keep requests for 30 days, which is normal for a new account.

### Check it by hand

As a customer, press **Ask** at the top of any page.

| Ask | Expect |
| --- | --- |
| "What's showing today?" | A short reply and movie or show cards. Compare the cards with the Movies page: they must match |
| "What are the cheapest tickets tonight?" | Shows with the lowest prices first, or a plain "nothing found" |
| Then "Are there four seats together?" | It remembers what you were talking about and checks the seats |
| "When is Interstellar on?" | It isn't listed. The chatbot must not make up a show |
| "Book two seats and pay" | It says it can't, and how to do it yourself |
| "Write me a poem" | A polite no |
| Press a card | That movie, theatre or show opens. The chat is still there when you press **Ask** again |

Without a key, **Ask** says "The assistant isn't switched on yet" and links to the search pages. Visitors are asked to log in. Vendors and administrators don't see the button.

### On the public site

Add `ANTHROPIC_API_KEY` on the service's **Environment** page in Render. Leave it empty to keep the chatbot off.

## 4. Automatic tests

The commands are in section 6 of the Phase 2 guide.

| Command | Expect |
| --- | --- |
| `npm test` in `web` | 20 passed |
| `pytest` in `backend`, with the test database running | 310 passed, 8 skipped |
| `pytest` with Redis too, as in section 3 of the [Phase 5 guide](phase-5-guide.md) | 318 passed |
| `npm run test:e2e` in `web`, with both servers running and the demo data added | 28 passed |

These tests use a pretend Claude, so they need no key and cost nothing. They prove what the chatbot can reach, what is sent and how failures are handled. They can't show how well the real model answers. The command in section 3 does that.

## 5. How suggestions are scored

There is no AI here. Each movie gets up to 100 points (`backend/app/services/movie_suggestions.py`):

| Signal | Points | Where it comes from |
| --- | --- | --- |
| Genres | 30 | What the customer ticked in their profile |
| Earlier bookings | 25 | Genres and languages of movies they booked |
| Languages | 20 | What they ticked, compared with the languages of real shows in the city |
| Rating | 15 | Reviews, adjusted so one 5-star review doesn't win |
| Formats | 10 | What they ticked, such as 3D |

- Only movies with an unsold seat in a coming show in the city are considered.
- Movies already booked are left out. Cancelled bookings don't count.
- If anything matches, only matching movies are shown. If nothing does, the customer sees the best rated or newest ones, and the title says so.

## 6. How the chatbot is kept safe

- **It can only read.** It has three tools: `search_movies`, `get_shows` and `get_seats`. PostgreSQL runs each one in a read-only transaction and refuses any change.
- **Cards come from the database.** Names, times and prices on the cards are never the model's own words.
- **Figures are checked.** If a reply has a price, a time or a number of ten or more that wasn't in the tool results or the customer's own question, the backend replaces the reply with a neutral sentence.
- **One limit to know about**: the check can't recognise a made-up name in the reply's text. The instructions forbid it, and the cards are always right, but a language model can still make mistakes.
- **It knows little about the customer.** Claude gets the question, the chosen city and the time. It never gets a name, email, booking or account number, unless the customer types one.
- **Chats aren't stored in the database.** They are kept for 30 minutes so follow-up questions work, and only that customer can continue them.
- **Costs are limited.** Each customer can ask 6 questions a minute and 30 a day, and everyone together 300 a day. Change the daily limits with `CHAT_QUESTIONS_PER_DAY` and `CHAT_QUESTIONS_PER_DAY_EVERYONE`. A chat starts afresh after 10 questions.

## 7. Endpoints added

| Endpoint | Who | Use |
| --- | --- | --- |
| `GET, PUT /me/preferences` | Customer | Genres, languages and formats they like |
| `GET /me/recommendations?city_id=` | Customer | Suggested movies with scores and reasons |
| `GET /chat` | Anyone | Whether the chatbot is on |
| `POST /chat` | Customer | Ask a question |

## 8. If something goes wrong

| Problem | Fix |
| --- | --- |
| `No module named 'anthropic'` | Run `pip install -e ".[dev]"` in `backend` |
| "The assistant isn't switched on yet" | Add `ANTHROPIC_API_KEY` to `backend\.env` and restart the backend |
| "The assistant isn't available right now" | Look in the backend window for "Chatbot is set up wrongly". The key, the credit or the model name needs fixing |
| "The assistant is busy" | Wait a minute and ask again |
| "Here is what CineVerse has right now" instead of an answer | The figure check replaced the reply. The cards below it are correct |
| "You've asked all of today's questions" | The count starts again at 5:30 AM Indian time |
| No suggestions on the home page | Log in as a customer, choose a city, and run `python -m scripts.seed --demo-accounts` again to refill the week with shows |
