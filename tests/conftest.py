"""Keep the tests away from the user's real record of shown layouts (src/timed_generation.LayoutStore)."""

import os
import tempfile

os.environ.setdefault("NWFC_HISTORY_FILE", os.path.join(tempfile.mkdtemp(prefix="nwfc-history-"), "layout_history.jsonl"))
