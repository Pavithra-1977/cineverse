# Phase 10 guide: the hall in 3D

Customers can now see the hall in 3D, look at the screen from a seat before choosing it, and pick seats there. The 2D map is still what everyone sees first.

This is the last phase of the web plan.

If you haven't set the project up yet, do sections 1 to 4 of [phase-2-guide.md](phase-2-guide.md) first, then go to section 2 here.

## 1. Update from an earlier phase

There are two new website packages, `three` and `@react-three/fiber`. The backend and database haven't changed, apart from the version number.

```powershell
cd web
npm install
npm run dev
```

Start the backend in a second window as usual.

## 2. Check it by hand

Log in as `customer@demo.example`, open a movie, choose a show and press **Choose seats**. Keep a second browser open on the same seat map, logged in as another customer.

| Do this | Expect |
| --- | --- |
| Open the seat page | The 2D map |
| Press **3D view** | The hall from behind, with the movie's name on the screen. Seat colours match the list below it |
| Drag sideways, or use the round arrows and the magnifiers | The hall turns, or comes closer |
| Hold Ctrl and turn the mouse wheel, or pinch on a phone | It zooms. Without Ctrl, the page scrolls as usual |
| Move the mouse over a seat | Its name, type, price and state appear below |
| Press a free seat | It turns cream with a green marker, and the price appears in the bar |
| Press a folded seat | Nothing is chosen. The line below says it's booked or being booked |
| Press **See the screen from** and the seat's name | You sit in that seat. Drag to look around |
| Press **Back to the whole hall**, then **2D map** | The same seat is selected there |
| Press **Hold for 5 minutes** in one browser, with 3D open in the other | The seat folds in the other browser at once |
| Use only Tab and Enter | Every camera button works. To choose seats with the keyboard, use the 2D map |
| Open it on a phone | A tap chooses a seat, and sliding up or down still scrolls the page |

## 3. Automatic tests

The commands are in section 6 of the Phase 2 guide.

| Command | Expect |
| --- | --- |
| `npm test` in `web` | 23 passed |
| `pytest` in `backend`, with the test database running | 318 passed, 9 skipped |
| `pytest` with Redis too, as in section 3 of the [Phase 5 guide](phase-5-guide.md) | 327 passed |
| `npm run test:e2e` in `web`, with both servers running and the demo data added | 37 passed |

The four new browser tests are in `web/tests/e2e/hall3d.spec.ts`. They choose a seat by pointing at the real 3D picture, check that another customer sees it taken, use the camera with the keyboard, tap on a phone-sized screen, and open the page on a browser without 3D.

## 4. How it works

- **One set of seats.** The 2D map and the 3D view get the same live seats, choices and prices from `SeatsPage.tsx`. The 3D view has no way of its own to hold or book, so every backend check still applies.
- **Taken seats are folded, not just darker.** Your seats have a marker. So nobody has to rely on colour.
- **Downloaded only when asked for.** The 3D code is about 250 KB, and loads when someone presses **3D view**. Other pages are no larger than before.
- **Easy on the battery.** The picture is drawn again only when something changes. While nobody touches it, nothing is drawn.
- **Reduced motion.** With that system setting on, the camera jumps to its new place instead of flying.

| File in `web/src/features/seats` | What it does |
| --- | --- |
| `SeatViews.tsx` | The **2D map** and **3D view** buttons, and the message if 3D can't start |
| `Hall3D.tsx` | The buttons and text around the picture |
| `HallScene.tsx` | The hall, the seats and the camera |
| `hall3d.ts` | Where each row and seat stands |

## 5. Limits to know about

- **The view is an illustration.** Vendors enter rows and gaps, not measurements, so the slope, the screen size and the distances are typical figures. The page says so. You can change them at the top of `hall3d.ts`.
- **The keyboard can't pick seats inside the 3D picture.** The 2D map does that.
- **Not tested on a real phone or graphics card yet.** The tests ran in Chrome with the 3D drawn by the processor. The largest hall the site allows room for, 40 rows of 60, opened and worked there.

## 6. If something goes wrong

| Problem | Fix |
| --- | --- |
| `Failed to resolve import "@react-three/fiber"` | Run `npm install` in `web` |
| "The 3D view couldn't start on this device" | Turn on **Use graphics acceleration when available** in Chrome's system settings, or use the 2D map |
| `THREE.Clock: This module has been deprecated` in the browser console | Harmless. It comes from inside `@react-three/fiber` |
