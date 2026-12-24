from app.core.config import Settings
from app.core.storage import ensure_bucket


def main() -> None:
    ensure_bucket(Settings())


if __name__ == "__main__":
    main()
