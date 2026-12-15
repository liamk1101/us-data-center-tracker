from tracker.cli import main

import sys

for _stream in (sys.stdout, sys.stderr):      # Windows consoles default to cp1252; page text is Unicode
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")
raise SystemExit(main())
