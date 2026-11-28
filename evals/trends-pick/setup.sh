#!/bin/bash
# The run's working directory starts empty: give the agent its fixtures there.
set -euo pipefail
mkdir -p ./resources
cp -r "$(dirname "$0")/resources/." ./resources/
