#!/usr/bin/env python3
"""Set up the OpenCode API key for the Signal service.

Usage:
  cd /home/dp/projects/signal
  python scripts/setup_key.py YOUR_OPENCODE_API_KEY
"""

import sys
import os
from pathlib import Path


def main():
    if len(sys.argv) < 2:
        print("Usage: python scripts/setup_key.py YOUR_OPENCODE_API_KEY")
        sys.exit(1)

    key = sys.argv[1].strip()
    if not key:
        print("Error: key cannot be empty")
        sys.exit(1)

    service_path = Path("/home/dp/projects/signal/signal.service")

    lines = service_path.read_text().splitlines()
    new_lines = []
    replaced = False
    for line in lines:
        if line.strip().startswith("Environment=") and "OPENCODE_API_KEY" in line:
            new_lines.append(f'Environment="OPENCODE_API_KEY={key}"')
            replaced = True
        else:
            new_lines.append(line)

    if not replaced:
        new_lines.append("")
        new_lines.append(f'# OpenCode is the primary endpoint for all analysis.')
        new_lines.append(f'# Xavier serves as fallback only when OpenCode is unreachable.')
        new_lines.append(f'Environment="OPENCODE_API_KEY={key}"')

    service_path.write_text("\n".join(new_lines) + "\n")
    print(f"Key written to {service_path}")

    # Reload and restart
    ret1 = os.system("systemctl --user daemon-reload")
    ret2 = os.system("systemctl --user restart signal.service")
    if ret1 != 0 or ret2 != 0:
        print("Warning: systemctl commands may have had issues")
    print("Done - service restarted")


if __name__ == "__main__":
    main()
