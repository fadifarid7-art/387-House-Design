#!/bin/bash
# Check every price in the material list from this computer, then rebuild the spreadsheet.
#   bash run.sh                 check everything (about 30-40 min; leave the Chrome window open)
#   bash run.sh --setup         first time only
#   bash run.sh --only lowes menards costco amazon     just those stores
#   bash run.sh --missing       only links with no price yet
cd "$(dirname "$0")"
./.venv/bin/python check_prices.py "$@" || exit 1
if [[ "$*" != *--setup* ]]; then
  ./.venv/bin/python ../build.py ../Material_List_441_390.xlsx && echo "Updated: $(cd ..; pwd)/Material_List_441_390.xlsx (open it in Excel; totals recalculate)"
fi
