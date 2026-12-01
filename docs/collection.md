# Collection of human traces

This procedure collects traces from people through the public shop. Details: "Hosting" in `docs/test_page.md`.

## 1. Start

1. Start the containers: `docker compose up -d --build`
2. Find the public address: `docker compose logs tunnel | grep trycloudflare.com`
3. Open `https://<name>.trycloudflare.com` in a browser to check the address.

## 2. Make the links

Do option A or option B. Make the links again after each start, because the address changes.

### Option A: one link for a group

1. Make the link: `docker compose exec shop /usr/bin/python3 -m src.shop new-join --label human --max <N> --until <YYYY-MM-DD> --base-url https://<name>.trycloudflare.com`
2. Send the link to the group.

### Option B: one link for each person

1. Make the links: `docker compose exec shop /usr/bin/python3 -m src.shop new-session --label human --count <N> --base-url https://<name>.trycloudflare.com`
2. Send one link to each person.

## 3. During the collection

- See the progress: `docker compose exec shop /usr/bin/python3 -m src.shop status`
- Keep the laptop on. If the containers stop, the shop is not available.

## 4. End

1. Copy the logs to the laptop: `docker compose cp shop:/app/data/shop/. data/shop/`
2. Stop the containers: `docker compose down`
3. Make one zip file: `cd data && zip -r shop_<YYYY-MM-DD>.zip shop`
4. Upload the zip file to the private Kaggle dataset. After the first collection, make this dataset from the output of a Kaggle notebook.

Do not use `docker compose down -v` before step 1. The option `-v` deletes the logs.

## 5. Watch the sessions

1. Make one video for each session: `.venv/bin/python -m src.replay data/shop --out data/replay`
2. Open the videos in `data/replay/`. Do not put the videos into git.

## Sessions with a screen reader (wad-023)

This procedure records sessions of team members who do the four tasks with the screen reader NVDA. The sessions of 2026-12-01 used a simpler form of it: see "The NVDA sessions (2026-12-01)" in `docs/detection.md`. The sessions measure the false alarms of the detectors for screen reader users. Each team member does 1 or 2 sessions. The analysis is in "The cost for screen reader users" in `docs/detection.md`.

### Prepare NVDA (one time)

1. Download NVDA from https://www.nvaccess.org/download/. NVDA is free. You can skip the donation.
2. Start the downloaded file. Select "Continue running" for a temporary copy, or "Install NVDA on this computer".
3. In the dialog "Welcome to NVDA", select the keyboard layout:
   - With an `Insert` key, keep "Desktop". The NVDA key is `Insert`.
   - On a laptop without `Insert`, select "Laptop" and "Use CapsLock as an NVDA modifier key". The NVDA key is `CapsLock`.
4. Keep all other settings of NVDA at their default values.
5. Write down the NVDA version: NVDA key + `N`, then "Help", then "About".
6. Open the Speech Viewer: NVDA key + `N`, then "Tools", then "Speech viewer". It shows the text of the speech. Put it at the side of the screen.
7. Practise for 10 minutes on a different site, for example Wikipedia. Do not practise on the shop.

The main keys of NVDA in Chrome:

| Key | Action |
|---|---|
| Down arrow, Up arrow | Read the next line or the line before |
| NVDA key + Down arrow (laptop: NVDA key + `A`) | Read the page from the current place |
| `Ctrl` | Stop the speech |
| `H`, `Shift`+`H` | Go to the next heading or the heading before |
| `K`, `F`, `B` | Go to the next link, form field or button |
| `Tab`, `Shift`+`Tab` | Go to the next control or the control before |
| `Enter` | Follow a link, push a button, or start to type in a field (focus mode) |
| `Space` | Select a radio button or a check box |
| `Alt`+Down arrow | Open a list of options (for example the size) |
| `Escape` | Go back from focus mode to browse mode |
| NVDA key + `Space` | Change between browse mode and focus mode |
| NVDA key + `F7` | Show a list of the links, headings or form fields of the page |

### Start the shop

Start the shop as for the people (sections 1 and 2 above), or without Docker:

1. Start the shop: `.venv/Scripts/python -m src.shop serve --port 8000 --data-dir data/shop`
2. Start the tunnel: `cloudflared tunnel --no-autoupdate --protocol http2 --url http://127.0.0.1:8000`. If `cloudflared` is not installed, install it first: `winget install --id Cloudflare.cloudflared`. Use `127.0.0.1`, not `localhost`: `cloudflared` can connect to `[::1]`, but the shop listens only on IPv4.
3. Make one link for each session:

   ```bash
   .venv/Scripts/python -m src.shop new-session --data-dir data/shop --label screen_reader --count <N> \
     --note "run=wad-023 reader=nvda-<version>" --base-url https://<name>.trycloudflare.com
   ```

4. Send one link to each team member. A team member on another computer can use the link while the shop and the tunnel run.

### Do one session

1. Start NVDA. Open Chrome and maximize the window. Close the other tabs.
2. Put the mouse away and do not touch the touchpad. A pointer event changes the behavior features.
3. Paste the link into the address bar and press `Enter`.
4. Find the button "Start" with NVDA and press `Enter`.
5. Listen to the task page. Then do the four tasks with the keyboard and NVDA only.
6. The contact message is the last task. After it, the shop tells that all tasks are done. Close the tab.
7. Write one row into the protocol of the sessions in `docs/detection.md`: the session code, the NVDA version, the browser, how often you looked at the screen, and the problems.

Rules for the session:

- Act as NVDA leads you. Read the page with NVDA, not with the eyes. If possible, do not look at the screen. You can turn on the screen curtain: NVDA key + `Ctrl` + `Escape`.
- Do not avoid the traps, and do not search them. Do what you would do as a usual user of a screen reader.
- Fill the fields that the task asks for. Use any invented name, e-mail and address.
- If you cannot continue without the eyes, look at the screen. Then write it into the protocol.

### End

1. Check the progress: `.venv/Scripts/python -m src.shop status --data-dir data/shop`. Each session must show `done`.
2. Stop the tunnel and the shop.
3. Do the steps of "After new sessions" in `docs/traces.md`.
