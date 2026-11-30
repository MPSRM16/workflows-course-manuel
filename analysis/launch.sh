#!/usr/bin/env bash
set -euo pipefail

cohort=${1:-BRCA}
workers=${2:-1}      # parallel fits; CPUs requested = workers

# job 1: comparison; --parsable prints just the job ID
jid=$(sbatch --parsable --cpus-per-task=$workers --job-name=compare-$cohort -o compare-%j.log \
      --wrap="./compare_dependency.py --workers=$workers $cohort KRAS PIK3CA")
jid=${jid%%;*}
echo "compare job: $jid ($cohort, $workers worker(s), $workers CPU(s))"

# job 2: plot on one CPU, starts only if job 1 exits with status 0
pid=$(sbatch --parsable --dependency=afterok:$jid --job-name=plot-$cohort -o plot-%j.log \
      --wrap="python3 plot_dependency.py $cohort")
echo "plot job: ${pid%%;*} (after $jid)"
