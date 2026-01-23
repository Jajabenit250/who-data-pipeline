#!/bin/bash

# WHO Data Pipeline - Daily Run Script
# Usage: ./run_daily.sh
# Add to crontab: 0 0 * * * /path/to/who-data-pipeline/run_daily.sh

# 1. Set Directory to Script Location
cd "$(dirname "$0")" || exit

# 2. Setup/Activate Virtual Environment
VENV_DIR=".venv"

if [ ! -d "$VENV_DIR" ]; then
    echo "Creating virtual environment..."
    python3 -m venv $VENV_DIR
fi

# Activate
source $VENV_DIR/bin/activate

# 3. Install Dependencies (ensure up to date)
# Quiet mode to reduce log noise in cron
pip install -r requirements.txt -q

# 4. Run Pipeline
# Defaults to Life Expectancy. 
# Use --all to run for ALL 2000+ indicators (takes a long time).
# use --indicator COD_DATA for specific code.

echo "Starting Pipeline run at $(date)"
# Default: run one indicator for testing. 
# Uncomment below for full run:
# python3 pipeline.py --all

python3 src/pipeline.py --indicator WHOSIS_000001 >> "$LOG_FILE" 2>&1
echo "Pipeline run finished at $(date)"
