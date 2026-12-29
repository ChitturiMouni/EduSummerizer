"""Keep automated tests away from the developer's persistent database."""

import os


os.environ.setdefault("EDUSUMMERIZER_DATABASE_URI", "sqlite://")
