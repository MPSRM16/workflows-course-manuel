#!/usr/bin/env bash
set -e

compare_job=$(sbatch --parsable --cpus-per-task=1 --mem=2G --time=00:05:00 \
    --output=compare-%j.log --wrap="python3 compare_dependency.py")
sbatch --dependency="afterok:$compare_job" --cpus-per-task=1 --mem=1G --time=00:05:00 \
    --output=plot-%j.log --wrap="python3 plot_dependency.py"
