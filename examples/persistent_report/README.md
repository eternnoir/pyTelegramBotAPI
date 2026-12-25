# Finish a report while the bot is offline

Send `/report 2026-04` in a private chat. The handler saves that user's
April invoice amounts in SQLite and replies with `pending`. You can stop
the bot, run a worker, start the bot again and ask for `/status 2026-04`.

## Try it without Telegram

From this directory, use Python 3.11+ with pyTelegramBotAPI installed.

```sh
python -m unittest -v test_report_bot
```

The tests dispatch synthetic messages through both `TeleBot` and
`AsyncTeleBot`. They replace `reply_to` locally. A fresh process runs
the worker without a token. The tests cover a missed reply, an interrupted worker,
repeated commands and a second user asking for the same month.

## Try it in a private chat

Use a development bot with no webhook or other poller.
Keep the SQLite file in a private directory on one persistent
local disk. Replace the example path with that same absolute path in both terminals.

1. In terminal A, put your development bot token in `BOT_TOKEN`. Choose
   a new path, initialize it once and start **one** bot. For the async
   version, replace `sync` with `async` in both startup commands.

   ```sh
   python report_bot.py init /absolute/path/reports.sqlite
   python report_bot.py sync /absolute/path/reports.sqlite
   ```

2. Send `/report 2026-04` to the bot. If the reply goes missing, ask for
   `/status 2026-04`. Once you see `pending`, stop A with Ctrl+C.

3. In terminal B, without the token, run the worker once. It prints
   `completed`. If you run it again with no other work, it prints `idle`.

   ```sh
   python report_bot.py work /absolute/path/reports.sqlite
   ```

4. Restart A with the same file.

   ```sh
   python report_bot.py sync /absolute/path/reports.sqlite
   ```

   Send `/status 2026-04`. Expect `2026-04: 2 invoices, 125 cents.`

The first request fixes the input for that user and month. Repeating
`/report` returns the saved state. `/status` only reads it. The async
handler uses `asyncio.to_thread` for SQLite. The calculation runs in
the worker in either version.

This uses synthetic amounts. In a real app, keep quick sums in the handler.
Use one worker and a calculation you can safely repeat. If it stops before
saving the answer, the next run can repeat the calculation. Use a separate
database per bot. Before making a bot public, decide who can submit jobs,
how much they may queue and how long to retain user IDs and reports.
