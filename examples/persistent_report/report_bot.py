"""Acknowledge a report after saving it. Look it up later in the same private chat."""

import argparse
import asyncio
import os
import re

from reports import Jobs


def answer(message, jobs):
    from telebot.util import extract_arguments, extract_command

    sender = message.from_user
    if not sender or sender.is_bot or message.chat.id != sender.id:
        return None

    month = (extract_arguments(message.text) or "").strip()
    if not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", month):
        return "Use YYYY-MM, for example /report 2026-04 or /status 2026-04."

    if extract_command(message.text) == "report":
        receipt = jobs.submit(sender.id, month)
    else:
        receipt = jobs.read(sender.id, month)

    if receipt is None:
        return f"No report for {month}."
    if receipt["state"] == "pending":
        return f"{month} is pending. Check with /status {month}."
    result = receipt["result"]
    return f"{month}: {result['count']} invoices, {result['total_cents']} cents."


def register(bot, jobs):
    @bot.message_handler(commands=["report", "status"], chat_types=["private"])
    def report(message):
        text = answer(message, jobs)
        if text:
            bot.reply_to(message, text)


def register_async(bot, jobs):
    @bot.message_handler(commands=["report", "status"], chat_types=["private"])
    async def report(message):
        # The short SQLite operation can still block on a lock.
        text = await asyncio.to_thread(answer, message, jobs)
        if text:
            await bot.reply_to(message, text)


async def poll_async(jobs):
    from telebot.async_telebot import AsyncTeleBot

    bot = AsyncTeleBot(os.environ["BOT_TOKEN"])
    register_async(bot, jobs)
    await bot.infinity_polling()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["init", "sync", "async", "work"])
    parser.add_argument("database", help="absolute path to a private SQLite file")
    args = parser.parse_args()
    jobs = Jobs(args.database)

    if args.mode == "init":
        jobs.init()
    elif args.mode == "work":
        print("completed" if jobs.work_one() else "idle")
    elif args.mode == "async":
        asyncio.run(poll_async(jobs))
    else:
        from telebot import TeleBot

        bot = TeleBot(os.environ["BOT_TOKEN"])
        register(bot, jobs)
        bot.infinity_polling()


if __name__ == "__main__":
    main()
