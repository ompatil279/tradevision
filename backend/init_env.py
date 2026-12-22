"""Initialize a new local Compose environment without replacing existing secrets."""

from pathlib import Path
from secrets import token_hex

if __name__ == "__main__":
    path = Path(".env")
    if not path.exists():
        with path.open("x") as f:
            f.write("POSTGRES_PASSWORD=" + token_hex(24) + "\n")
        path.chmod(0o600)
