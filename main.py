"""Regenerate the provisional film from storyboard.json.

    python main.py

Validates the storyboard, rebuilds the radio cut from cached narration, and
exports 16:9 and 9:16 MP4s. Cached narration is reused. This command does not
call Gemini or Cloudflare. Generate new speech only with:

    python -m pipeline.narration --generate scene_02
"""

from __future__ import annotations

import sys

from pipeline.export_film import main as export_film
from pipeline.__main__ import cmd_radio_cut, cmd_validate


def main() -> int:
    code = cmd_validate()
    if code != 0:
        return code
    code = cmd_radio_cut()
    if code != 0:
        return code
    return export_film()


if __name__ == "__main__":
    sys.exit(main())
