"""Offline tests: real command handlers, mocked replies, synthetic IDs."""

import asyncio
import inspect
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

from telebot import TeleBot
from telebot.async_telebot import AsyncTeleBot
from telebot.types import Message

from report_bot import register, register_async
from reports import Jobs

HERE = Path(__file__).resolve().parent
OWNER, OTHER = 101, 202


class BotChecks:
    def setUp(self):
        self.enterContext(patch("socket.getaddrinfo", side_effect=AssertionError("network")))
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "jobs.sqlite3"
        Jobs(self.path).init()

    async def ask(self, text, user=OWNER, chat=None, chat_type="private"):
        """Send one command to a fresh bot; return its reply text or None."""
        bot = self.make_bot(Jobs(self.path))
        handled = bot.process_new_messages([Message.de_json({
            "message_id": 1, "date": 1, "text": text,
            "from": {"id": user, "is_bot": False, "first_name": "Example"},
            "chat": {"id": user if chat is None else chat, "type": chat_type},
        })])
        if inspect.isawaitable(handled):
            await handled
        self.assertLessEqual(bot.reply_to.call_count, 1)
        return bot.reply_to.call_args.args[1] if bot.reply_to.called else None

    async def work(self):
        env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR") if k in os.environ}
        done = await asyncio.to_thread(
            subprocess.run,
            [sys.executable, "-EB", "report_bot.py", "work", str(self.path)],
            cwd=HERE, env=env, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout.strip()

    async def test_report_survives_restart_and_stays_private(self):
        self.assertIn("No report", await self.ask("/status 2026-04"))
        for command in ("/report", "/report", "/status"):
            self.assertIn("pending", await self.ask(f"{command} 2026-04"))
        self.assertEqual(await self.work(), "completed")
        self.assertEqual(await self.work(), "idle")  # The repeat request added no work.
        self.assertIn("125 cents", await self.ask("/status 2026-04"))
        self.assertIn("No report", await self.ask("/status 2026-04", user=OTHER))
        self.assertIn("125 cents", await self.ask("/report 2026-04"))
        self.assertEqual(await self.work(), "idle")

    async def test_missed_reply_and_interrupted_worker(self):
        await self.ask("/report 2026-05")  # Discard the reply.
        with patch("reports.summarize", side_effect=InterruptedError):
            with self.assertRaises(InterruptedError):
                Jobs(self.path).work_one()
        self.assertIn("pending", await self.ask("/status 2026-05"))
        self.assertEqual(await self.work(), "completed")
        self.assertIn("875 cents", await self.ask("/status 2026-05"))

    async def test_invalid_month_explains_format(self):
        for text in ("/report", "/report 2026-13", "/status April"):
            with self.subTest(text=text):
                self.assertIn("YYYY-MM", await self.ask(text))

    async def test_other_chats_are_ignored(self):
        for where in ({"chat_type": "group"}, {"chat": OTHER}):
            for command in ("/report", "/status"):
                with self.subTest(command=command, **where):
                    self.assertIsNone(await self.ask(f"{command} 2026-04", **where))
        self.assertIn("No report", await self.ask("/status 2026-04"))


class SyncBotTest(BotChecks, unittest.IsolatedAsyncioTestCase):
    def make_bot(self, jobs):
        bot = TeleBot("1:EXAMPLE", threaded=False, validate_token=False)
        bot.reply_to = Mock()
        register(bot, jobs)
        return bot


class AsyncBotTest(BotChecks, unittest.IsolatedAsyncioTestCase):
    def make_bot(self, jobs):
        bot = AsyncTeleBot("1:EXAMPLE", validate_token=False)
        bot.reply_to = AsyncMock()
        register_async(bot, jobs)
        return bot


if __name__ == "__main__":
    unittest.main()
