import argparse
import asyncio
import getpass

from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.config import Settings
from app.core.database import create_runtime_engine
from app.modules.accounts.services import create_user


async def _create_user(username: str, password: str) -> None:
    engine = create_runtime_engine(Settings())
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            user = await create_user(session, username, password)
            print(user.id)
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("create-user")
    create.add_argument("--username", required=True)
    args = parser.parse_args()
    if args.command == "create-user":
        password = getpass.getpass("Password: ")
        asyncio.run(_create_user(args.username, password))


if __name__ == "__main__":
    main()
