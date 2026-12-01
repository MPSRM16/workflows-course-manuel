# Exercise 1 — Tidy Data and Parallel MCMC

## 0. Preparation

* **Repository and data:** Cloned `mschubert/workflows-course` on the course server and ran `make -C data check` from the repository root. This downloaded the two required DepMap files (`CRISPRGeneEffect.csv`, 409 MB, and `Model.csv`, 631 KB) into `data/` and verified their checksums.
* **Python environment:** The cluster's default Python did not provide the packages the scripts need (pandas, NumPy, PyMC, Matplotlib), so I created a dedicated conda environment named `exercises` (Python 3.12) and installed the required packages into it. Dask was added for Step 3. All scripts were run with this environment active, which is why the shebang resolves to its interpreter.
* **Working directory:** All scripts were run from `analysis/`, because their input paths (`../data/...`) are relative to it.

## 1. Baseline & Shebang Explanation

* **Executable permissions & execution:** Made `compare_dependency.py` and `plot_dependency.py` executable with `chmod +x` and ran `./compare_dependency.py` followed by `./plot_dependency.py`.
* **How the shebang selects the interpreter:** Line 1 (`#!/usr/bin/env python3`) instructs the Linux kernel to invoke `/usr/bin/env` with `python3` as its argument. `env` searches the directories in `$PATH` in order and runs the first `python3` binary it finds—selecting the Python 3.12 interpreter inside the active `exercises` Conda environment rather than a hardcoded system Python path.
* **Baseline results (`BRCA` vs. `LUAD`):**
  * `KRAS` ($n_{\text{LUAD}} = 53$, $n_{\text{BRCA}} = 19$): posterior median difference $+0.324$ (95% CrI $[-0.035, 0.662]$), indicating stronger dependency in LUAD than BRCA (credible interval slightly overlaps zero).
  * `PIK3CA` ($n_{\text{LUAD}} = 53$, $n_{\text{BRCA}} = 19$): posterior median difference $-0.415$ (95% CrI $[-0.645, -0.190]$), indicating stronger dependency in BRCA than LUAD.

## 2. Rewrite with pandas

* **Unchanged `fit()`:** The supplied `fit()` stays at the top of `compare_dependency.py` untouched. Everything below it was rewritten.
* **Command line:** `argparse` replaces the hardcoded `GENES` and `COHORT`. The script takes the comparison cohort's `OncotreeCode` followed by one or more gene symbols, plus an optional `--workers` (default 1):
  `./compare_dependency.py BRCA KRAS PIK3CA`
* **Data preparation pipeline:**
  1. `Model.csv` is read with `usecols=["ModelID", "OncotreeCode"]` and filtered to LUAD and the cohort. `is_cohort` is 0 for LUAD and 1 for the cohort.
  2. The header of `CRISPRGeneEffect.csv` is read first (`nrows=0`). Column names like `KRAS (3845)` are shortened to `KRAS` with `partition(" (")`. Only the ID column and the requested genes are loaded with `usecols`.
  3. A typo in a gene symbol stops the script with a `genes not found` error instead of silently dropping the gene.
  4. The two tables are joined on `ModelID` with `validate="one_to_one"`, so pandas raises an error if the join would duplicate a model.
  5. `melt` reshapes to one row per model and gene, `dropna` removes missing scores, and `groupby("gene")` gives one group per fit.
* **Filenames:** The output is `compare_dependency-{cohort}.tsv`. `plot_dependency.py` also takes the cohort as a positional argument, reads `compare_dependency-{cohort}.tsv` and writes `plot_dependency-{cohort}.pdf`.
* **Validation against the starter (`BRCA`):** I saved the starter's output as `no_command_line_compare_dependency-BRCA.tsv` and compared it with the output of the `argparse` version (`./compare_dependency.py BRCA KRAS PIK3CA`). Both give the same results: the same counts (53 LUAD, 19 BRCA) and the same medians and credible intervals for KRAS and PIK3CA. The only difference is the line endings (the starter's `csv.DictWriter` writes `\r\n`, pandas writes `\n`), which disappear once the `\r` characters are stripped.
* **`LUSC` vs. `LUAD`:**
  * `KRAS` ($n_{\text{LUAD}} = 53$, $n_{\text{LUSC}} = 21$): posterior median difference $+0.441$ (95% CrI $[0.107, 0.787]$), indicating weaker dependency in LUSC than LUAD (interval excludes zero).
  * `PIK3CA` ($n_{\text{LUAD}} = 53$, $n_{\text{LUSC}} = 21$): posterior median difference $-0.111$ (95% CrI $[-0.233, 0.004]$), indicating a slightly stronger dependency in LUSC, with weak evidence (interval touches zero).
* **Plots:** `python3 plot_dependency.py BRCA` and `python3 plot_dependency.py LUSC` each wrote their own PDF without overwriting the other.

## 3. One MCMC fit per worker

* **Division of labour:** pandas prepares the data (read, filter, join, reshape, one table per gene) and writes the final TSV. Dask only distributes the independent `fit()` calls. `fit()` itself is unchanged.

  ```
  CSV files → pandas: read, filter, join, reshape, groupby → one table per gene
            → serial: for loop calls fit() gene by gene
              Dask:   delayed(fit) sends each gene to a worker process
            → results (list of dicts) → pandas: DataFrame.to_csv → TSV
  ```

* **Serial loop first:** With `--workers=1`, the script loops over the genes in the main process and calls `fit()` once per gene:
  ```python
  results = []
  for gene, d in groups:
      results.append(fit(gene, d.is_cohort, d.score, args.cohort))
  ```
* **One fit per worker with Dask processes:** The `--workers` argument (default 1) sets the number of worker processes. With `--workers=N` (N > 1), `delayed(fit)(...)` records one lazy task per gene, and `delayed(list)(tasks).compute(scheduler="processes", num_workers=N)` runs them on N worker processes. Processes are used instead of threads because MCMC sampling is CPU-bound and the GIL would serialize threads. Each fit uses one CPU (`cores=1`). The `if __name__ == "__main__":` guard stops worker processes from re-running the script. Results come back in task order, so the TSV rows keep the same order as in the serial run.
* **Slurm:** The timed runs were submitted with `srun --cpus-per-task=<workers>`, so each job had at least as many CPUs as workers (at most 5, as required).
* **Exercise case (`BRCA KRAS PIK3CA`, 1 vs 2 workers):**

  | Run | 1 worker | 2 workers |
  |---|---|---|
  | Direct on the login node | ~11-12 s | ~13-14 s |
  | Slurm: `srun --cpus-per-task=<workers>` | 12.1 s | 17.0 s |

  `diff` showed identical TSVs for 1 and 2 workers. Two workers were not faster. Reading the 409 MB CSV and importing pandas/PyMC happen once, before any fit starts, and cannot be shared between workers. Only two fits of about 1-2 s each can run in parallel, so the time saved is smaller than the cost of starting a second worker process. The timings are single runs on a shared cluster, so differences of a few seconds should not be over-interpreted.

* **Conclusion:** Dask processes pay off when there are many fits. For the 2-gene exercise case, start-up overhead dominates, so the serial loop is as fast or faster.
* **Plot:** `python3 plot_dependency.py BRCA` was run with the same cohort code as the comparison script.


## 4. Submit the comparison and its plot

* **Launcher `launch.sh`:** A Bash script that takes the cohort code (default `BRCA`) and an optional number of workers (default `1`), and submits two jobs from `analysis/`:
  * `sbatch --parsable --cpus-per-task=$workers --job-name=compare-$cohort -o compare-%j.log --wrap="./compare_dependency.py --workers=$workers $cohort KRAS PIK3CA"` queues the comparison. The number of CPUs requested matches the number of parallel fits (`workers`), so the default of 1 runs on a single CPU. `--parsable` prints only the job ID, which is stored in `jid`. `${jid%%;*}` strips the cluster name that `--parsable` appends (`id;cluster`) on multi-cluster setups, leaving just the ID.
  * `sbatch --parsable --dependency=afterok:$jid --job-name=plot-$cohort -o plot-%j.log --wrap="python3 plot_dependency.py $cohort"` queues the plot on one CPU immediately, but Slurm only starts it after the comparison job exits with status 0.
  * Job names include the cohort (`compare-BRCA`, `plot-BRCA`) so runs for different cohorts can be told apart in `squeue`. `%j` gives each job its own log file (`compare-<id>.log`, `plot-<id>.log`). The launcher echoes both job IDs, and `set -euo pipefail` stops it if a submission fails.
* **Run (`./launch.sh BRCA`):** Jobs 518 (`compare-BRCA`) and 519 (`plot-BRCA`) were submitted. `squeue` showed 519 pending with reason `(Dependency)` while 518 was queued. Afterwards `compare_dependency-BRCA.tsv` and `plot_dependency-BRCA.pdf` existed with fresh timestamps (the old files had been deleted first), and `compare-518.log` showed both fits finishing without errors. `./launch.sh LUSC` worked the same way.
* **Verification:** `sacct -j 518,519 ...` returned "Slurm accounting storage is disabled", so the outcomes were verified through the `squeue` dependency state, the log files and the freshly created output files.
* **Note:** The launcher submits my rewritten `compare_dependency.py`, which accepts the starter's arguments plus an optional `--workers=N` flag for running the fits in parallel. With the default of 1 worker it reproduces the starter's results.


* **FINAL NOTE**: The w something tsv files was just some testing including more genes and stuff to actually try to seee dask and number of cpu and workers actaully have some gain in performance
* **Larger test (20 genes, `srun --cpus-per-task=<workers>`):** o check whether the parallel path pays off when there is more work, I ran a 20-gene comparison with 1, 2 and 5 workers via srun --cpus-per-task=<workers>.  The 
  | Workers | Elapsed (s) | Speedup |
  |---|---|---|
  | 1 | 40.6 | 1.0× |
  | 2 | 32.5 | 1.25× |
  | 5 | 26.7 | 1.5× |

TSVs were identical across all three runs. Speedup is real but sub-linear because the CSV read and imports are serial and each worker process pays its own start-up cost. The extra TSV files in the directory come from these test runs.