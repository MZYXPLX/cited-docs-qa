"""Print the API's OpenAPI schema, which the front end's types are generated from.

    uv run python -m app.openapi

Needs no database and no keys.
"""

import json
import sys

from app.main import app


def main() -> None:
    json.dump(app.openapi(), sys.stdout, indent=1)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
