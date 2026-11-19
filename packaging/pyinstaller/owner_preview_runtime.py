"""Keep the Owner review executable on the existing preview workspace."""

import os
import sys
from pathlib import Path

# The normal distribution omits this hook. The test harness may inject a
# separate preview directory so an executable smoke test never opens user data.
test_root = os.getenv("AI_PROJECT_OS_OWNER_PREVIEW_TEST_DATA")
preview_root = Path(sys.executable).resolve().parents[2] / "workboard-windows" / "preview-data"
os.environ["AI_PROJECT_OS_DATA_DIR"] = str(Path(test_root).resolve() if test_root else preview_root)
sys.argv[1:1] = ["--port", "18741"]
