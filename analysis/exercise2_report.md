# Exercise 2 — Workflows: report

Workflow: DepMap CRISPR gene effects, cohort vs. LUAD baseline for KRAS and
PIK3CA, using the Python scripts. Final state: a data module that downloads and
verifies the inputs, an analysis workflow with a `{cohort}` wildcard (BRCA,
LUSC), run on Slurm through the executor and a profile. The code of the
intermediate states (Tasks 4–6) is recorded in `exercise_2_MISTAKES.md`, along
with a longer log of every step and mistake; the git history contains the
Tasks 1–3, Task 7 and final states.

---

## Task 1 — Connecting the scripts
Two rules (`compare_dependency`, `plot_dependency`) plus `rule all` requesting
the PDF. Named inputs separate the data (`../data/*.csv`) from the script, and
the script is listed as an input, so code changes trigger reruns.

**What I learned:** Snakemake connects rules *only* through identical file
paths, and it never reads the scripts: the declared paths must match what the
scripts really open. I hit this directly: my Exercise 1 command passed the
cohort as a positional argument, which the solution script would have read as
a *gene name*. Checking `--help` before writing `shell:` became a habit.

## Task 2 — Preview and run
Dry run → 3 jobs; real run created the table and PDF; a second run did nothing.
Snakemake works backwards from the target and runs a job only if its output is
missing or older than an input.

## Task 3 — Dependencies, failure and recovery
| Change | Reran |
|---|---|
| deleted the PDF | plot only |
| changed `plot_dependency.py` | plot only |
| changed `compare_dependency.py` | compare and plot |

A change reruns its step and everything *downstream* of it, never upstream.
Replacing the compare command with `false` made the rule fail (exit 1); plotting
never started, and Snakemake removed the failed job's output.

**Surprise:** `touch plot_dependency.py` did *not* trigger a rerun. For inputs
under 1 MB, Snakemake stores a content checksum and ignores a newer timestamp if
the content is identical; I confirmed this in the source (`max_checksum_file_size`).
**Key point:** Snakemake only detects failures signalled by a non-zero exit
status. A command that succeeds but writes wrong results looks like a correct
run and is never redone.

## Task 4 — Blocking `sbatch` in the rules
`sbatch --wait --chdir=$PWD --cpus-per-task=1 --mem=… --time=… --output=…-%j.log
--wrap='…'`. `squeue` showed the plot job submitted only after the compare job
finished; `sacct` confirmed the allocations (1 CPU, 2G / 1G, `0:0`).
Without `--wait`, `sbatch` returns immediately and Snakemake would continue
before the job exists; `--wait` returns the job's exit status. With `afterok`
Slurm enforces the order; here Snakemake does.

**Where I went wrong:** I first credited `--cores 4` with a faster run
(27 s → 13 s). `--cores` only limits Snakemake's local slots; each job still had
1 CPU, and the sampling itself took the same time. The likely cause was file
caching on the second run. Repeating both settings back to back gave identical
times (52.29 s each). Lesson: check whether the setting I changed can even
reach the thing that got faster.

## Task 5 — Downloading as a module
`data/Snakefile`: one rule per file (`curl --fail`, then
`grep {output} {input} | md5sum --check`, so each rule checks only its own
line of `md5sums.txt`), `workdir: workflow.basedir`, `localrule: True`.
Imported with `module data` + `use rule * from data as data_*`,
`prefix: "../data"`. `snakefile:` locates the module's *code*; `prefix:` is
prepended to its *file paths*, so its outputs match the analysis inputs. The
import has to come after `rule all`, or the module's own `all` becomes the
default target.

**A real incident that illustrated the task:** I interrupted an accidental
download with Ctrl+C. The matrix was left truncated under its real name.
Snakemake treated it as up to date; I only noticed because `reason:` named a
file I hadn't changed. `md5sum --check` → `FAILED`; re-downloading through the
rule fixed it. The checksum experiment (a fake expected hash via `echo`, forcing
only `download_model`) showed the other side: the rule failed and the file was
removed. **Verification only runs when the rule runs; existing files are never
rechecked.** That's a deliberate trade-off: Snakemake tracks whether files are
*stale*, while correctness is checked once, at creation.

**Should downloads be Slurm jobs?** No. They are network-bound, not CPU- or
memory-bound; queueing overhead (~16 s in Task 4) would exceed the download
time of `Model.csv`; and compute nodes often lack internet access.

## Task 6 — Slurm executor
Rules back to plain `python3 …`, with `threads`, `mem_mb`, `runtime`. The
cluster has no Slurm accounts (shown by `sacct`), so only
`slurm_partition=standard`, plus the course's `--slurm-status-command squeue`.
`sacct` matched the rule settings exactly.

**What the executor adds:** the rules no longer decide *where* they run (the
same Snakefile runs locally or on Slurm), resources are real settings, and
Snakemake tracks job IDs itself instead of one blocked `sbatch --wait` per job.
More `--jobs` can't parallelise a dependent chain. I also found that the
executor deletes the logs of successful jobs by default, and that inside each
job it starts a second Snakemake (`slurm-jobstep`) with the settings passed
base64-encoded.

## Task 7 — Profile
`profiles/slurm/config.yaml`: executor options at the top level;
`default-resources` (partition, 2048 MB, 5 min); `set-resources` giving
`plot_dependency` 1024 MB; `set-threads`. `sacct` confirmed the plot job got 1G.

**What belongs where:** I first thought "as much as possible in the YAML".
I revised that: settings that depend on *the place* (executor, job limit,
partition, account, Slurm options) belong in the profile; what *the step needs*
(memory, threads) belongs in the rule, because a profile is written per cluster
and that knowledge would otherwise not travel with the workflow. The profile can
still override rule values for a specific site.

## Task 8 — Wildcards
`compare_dependency-{cohort}.tsv` / `plot_dependency-{cohort}.pdf`,
`{wildcards.cohort}` in both commands, `expand()` over `["BRCA", "LUSC"]`,
`threads: 2` with `--workers {threads}`, `jobs: 2`. `squeue` showed both
comparisons running at once; `sacct` showed 2 CPUs each (4 fits in parallel).

Two things I had to work out: the profile's `set-threads` would silently
override `threads: 2`, so I removed it (the Task 7 conclusion in practice); and a
dry run showed `--workers 1` only because dry runs assume 1 core. With `--cores 2`
it showed 2, and the real run allocated 2.

**Deleting the LUSC table** reran exactly the LUSC compare and plot jobs; BRCA
was untouched. "Downstream" means only what depends on the changed file.

---

## Main takeaways
- Snakemake reasons about files, timestamps and exit statuses, never about
  what scripts do. Declarations must match reality.
- Stale ≠ wrong: workflows detect outdated or failed outputs, not incorrect
  ones. Checks belong in the step that creates a file.
- Read the `reason:` lines and verify with evidence (`sacct`, timestamps,
  checksums, repeated runs, dry runs before actual runs) before trusting an explanation.
- Separate *what a step needs* (rules) from *where it runs* (profile).

*FINAL NOTE* I worked through the tasks with an AI tutor that explained
concepts and gave hints; I wrote and ran the code myself, asked for worked
solutions where I got stuck, and kept the full log of mistakes in `MISTAKES.md`, 
a fully AI generated report of the mistakes I made in the development of this exercise,
which was updated after evry task of the exercise was complited.
