"""Entry point: start the Osuda Telegram bot.

Run with:  python run.py
Requires a .env file -- see .env.example and README.md -> Quickstart.
"""

import asyncio

from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession

import config
from handler import router


def build_bot() -> Bot:
    """Construct the Bot, attaching a proxy session only if one is configured.

    The proxy address comes from the TELEGRAM_PROXY environment variable. It
    is deployment-specific infrastructure and is never hardcoded here.
    """
    if config.TELEGRAM_PROXY:
        session = AiohttpSession(proxy=config.TELEGRAM_PROXY)
        return Bot(config.TOKEN, session=session)
    return Bot(config.TOKEN)


async def main() -> None:
    bot = build_bot()
    dp = Dispatcher()
    dp.include_router(router)
    await dp.start_polling(bot)


if __name__ == "__main__":
    # Print the resolved config before connecting, so a wrong model tag or a
    # stale proxy is visible in the logs immediately rather than inferred from
    # odd behaviour later.
    print(config.describe())
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Exited Osuda AI Bot")
