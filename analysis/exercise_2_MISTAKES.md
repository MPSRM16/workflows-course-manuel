# Exercise 2 — Mistakes and lessons

A running log of what went wrong, why, and the rule to remember.
Format per entry: **what I did → why it failed → the lesson.**

---

## Setup: pulling the Exercise 2 files

**1. `git pull` blocked by an untracked file**
- *What:* I had my own untracked `analysis/Snakefile` (from the warmup). Upstream added a tracked `analysis/Snakefile`.
- *Why it failed:* Git refuses to overwrite an untracked file during a merge.
- *Lesson:* Move or rename conflicting untracked files before pulling (`mv Snakefile Snakefile.mine`).

**2. Diverged branches**
- *What:* My branch had 2 commits (my Ex1), upstream had 3 (Ex1 solution + Ex2).
- *Lesson:* `git pull --no-rebase` merges them with a merge commit. Nothing is lost — my own commits stay in history.

**3. Merge conflicts in the scripts**
- *What:* My Ex1 versions and the solution changed the same lines in `compare_dependency.py` and `plot_dependency.py`.
- *Lesson:* `git checkout --theirs <file>` takes upstream's version, `--ours` keeps mine; then `git add` + `git commit`. `git merge --abort` undoes a merge in progress.

---

## Task 1: writing the Snakefile

**4. Thought I needed a `FILES` list variable at the top**
- *Why not:* In the warmup, the list existed only to feed `expand()` for *several* outputs. Task 1 has *one* target.
- *Lesson:* One target → a plain string. Lists + `expand()` come back in Task 8 (several cohorts).

**5. Left the target commented out**
- *What:* `#         "plot_dependency-BRCA.pdf"`
- *Why it failed:* `#` makes Snakemake ignore the line → `input:` is empty → syntax error.
- *Lesson:* Uncomment *every* line that should be code, not only the `rule` line.

**6. Confused input data (CSV) with output tables (TSV)**
- *What:* Looked for `Model.csv` in `analysis/` and only saw `.tsv` files.
- *Lesson:* The CSVs are raw DepMap downloads in `../data/` (hidden from git by `.gitignore`). The TSV is what the comparison *writes*. Flow:
  `../data/*.csv → compare_dependency.py → compare_dependency-BRCA.tsv → plot_dependency.py → plot_dependency-BRCA.pdf`

**7. Relative paths**
- *Lesson:* Paths resolve against the directory I run Snakemake from (`analysis/`). `..` = one folder up. Check any path with `ls <path>` before writing it.

**8. Missing commas between named inputs**
- *What:*
  ```python
  model="../data/Model.csv"
  gene_effect="../data/CRISPRGeneEffect.csv"
  ```
- *Lesson:* Each entry in a multi-item `input:` needs a trailing comma.

**9. Copied my Exercise 1 command as-is**
- *What:* `time srun --cpus-per-task=2 python3 compare_dependency.py --workers=2 LUSC KRAS PIK3CA`
- *Why it was wrong:*
  - `time` and `srun` don't belong here — Task 1 runs locally; Slurm comes in Tasks 4 and 6.
  - **`LUSC` as a bare word is read as a *gene*, not a cohort.** The cohort is the option `--cohort`; all positional arguments are genes.
- *Lesson:* Always check the script's interface first: `python3 compare_dependency.py --help`. Options have a name (`--cohort BRCA`), positional arguments don't.

**10. Passed a filename to the plot script**
- *What:* `"python3 plot_dependency.py plot_dependency-BRCA.pdf"`
- *Why it failed:* The plot script only takes `--cohort`; it builds the filenames itself. argparse would fail with `unrecognized arguments`.
- *Lesson:* `shell:` is the literal terminal command — use exactly the arguments the script accepts.

**11. Doubled quotes in `shell:`**
- *What:* `""python3 {input.script} ... PIK3CA""`
- *Why it failed:* `""` is a complete empty string; the rest of the line is then bare code → `SyntaxError ... Is this intended to be part of the string?`
- *Lesson:* One pair of quotes per string. Each line with a string has an even number of `"`.

**12. Then an unterminated string**
- *What:* After half-fixing #11, one stray `"` remained.
- *Lesson:* `unterminated string literal` = a quote opened but never closed. Snakemake's line number can point to the *start of the rule*, not the exact line — inspect the whole rule.
- *Debug recipe:* `sed -n 'START,ENDp' Snakefile | cat -A` shows hidden characters and line ends (`$`).

---

## Style (not errors, but worth fixing)

- **Use `{input.script}` instead of typing the script name in `shell:`.** Otherwise the filename lives in two places and Snakemake could track one file while running another.
- **Indent consistently: 4 spaces per level**, never mix tabs and spaces.

---

## Concepts I now understand

- Snakemake works **backwards** from the target in `rule all`, and runs a step only if its **output is missing or older than an input**.
- **Rules connect only through identical file paths** (output of one = input of the next). No "run after" setting exists.
- **Snakemake trusts what I declare.** It never reads my scripts — declared paths must match what the scripts actually read and write.
- `rule all` = *what I want*; the other rules = *recipes for how to make files*.
- Listing the script as an input makes **code changes trigger reruns**.

---

## Task progress and answers

### Task 1 — Connect the scripts ✅
Two rules (`compare_dependency`, `plot_dependency`) plus `rule all` requesting
`plot_dependency-BRCA.pdf`. Named inputs separate data (`model`, `gene_effect`)
from the script (`script`). Dry run built the DAG: 3 jobs
(`compare_dependency` → `plot_dependency` → `all`), every declared input found.

### Task 2 — Preview and run locally ✅
1. Moved the Ex1 outputs aside so the workflow had to create them.
2. `snakemake --dry-run --cores 1` → 3 jobs planned. Reasons:
   `compare_dependency` = *Missing output files*; `plot_dependency` = *Missing
   output files* + *Input files updated by another job*.
3. `snakemake --cores 1` → both outputs created at 15:16:
   ```
   203    Dec 11 15:16  compare_dependency-BRCA.tsv
   17221  Dec 11 15:16  plot_dependency-BRCA.pdf
   ```
4. Ran `snakemake --cores 1` again →
   `Nothing to be done (all requested files are present and up to date).`

**Why nothing ran the second time:**
Snakemake starts from the target in `rule all` (`plot_dependency-BRCA.pdf`) and
walks the DAG backwards. A job is scheduled only if its output is **missing** or
**older than one of its inputs**. After the first run:
- `compare_dependency-BRCA.tsv` exists and is newer than its inputs
  (`../data/Model.csv`, `../data/CRISPRGeneEffect.csv`, `compare_dependency.py`).
- `plot_dependency-BRCA.pdf` exists and is newer than its inputs
  (`compare_dependency-BRCA.tsv`, `plot_dependency.py`).

So every output is present and up to date, and no job needs to run. Rerunning
would only reproduce the same files.

*Detail:* besides timestamps, Snakemake also records metadata for each output in
`.snakemake/` (e.g. the rule's shell command, params, the set of input files).
By default a change there also triggers a rerun, even if no file timestamp
changed (`--rerun-triggers`). Nothing changed here either, so nothing reran.

### Task 3 — Explore dependencies (part 1: rerun experiments) ✅

The chain:
```
../data/*.csv + compare_dependency.py ──► [compare] ──► compare_dependency-BRCA.tsv
compare_dependency-BRCA.tsv + plot_dependency.py ──► [plot] ──► plot_dependency-BRCA.pdf
```

| # | Experiment | What reran | Snakemake's `reason:` |
|---|---|---|---|
| 1 | Deleted the PDF | plot only | `Missing output files: plot_dependency-BRCA.pdf` |
| 2 | Changed `plot_dependency.py` (appended a comment) | plot only | `Updated input files: plot_dependency.py` |
| 3 | Changed `compare_dependency.py` (appended a comment) | compare **and** plot | compare: `Updated input files: compare_dependency.py`; plot: `Input files updated by another job: compare_dependency-BRCA.tsv` |

**Explanations:**
1. **Deleting the PDF:** Snakemake walks back from the target. The PDF is missing,
   so `plot_dependency` must run. Its input, the table, exists and is newer than
   *its* inputs, so the expensive comparison is skipped and the table is reused.
2. **Changing the plot script:** `plot_dependency.py` is an input of the plot
   rule only. Changing it makes only the PDF out of date. The compare rule does
   not depend on it, so the table is reused.
3. **Changing the calculation script:** `compare_dependency.py` is an input of
   the compare rule, so the table is rebuilt. The table is an input of the plot
   rule, so the PDF becomes out of date too, and plotting reruns as well.

**General rule:** when something changes, Snakemake reruns the step that uses
it **and every step downstream of it**, never anything upstream. A change can
make later files stale, never earlier ones (the table does not depend on the PDF).
"Downstream" means only the steps that *depend on* the changed file: with
several cohorts (Task 8), changing the BRCA branch leaves the LUSC branch alone.

**Why the scripts must be declared as inputs:** without `script=` /
`plot_script=` in `input:`, Snakemake would not know the code changed, and the
outputs would silently stay stale.

**Surprise: `touch` alone did NOT trigger a rerun.**
- I expected `touch plot_dependency.py` (newer timestamp, same content) to rerun
  the plot. Snakemake said `Nothing to be done`.
- Reason: for every input **smaller than 1 MB**, Snakemake stores a **checksum of
  its content** in `.snakemake/` when a job runs. If such a file has a newer
  timestamp but the same checksum, Snakemake treats it as unchanged.
  (Setting: `max_checksum_file_size = 1000000` bytes, Snakemake 9.)
- Large files such as `CRISPRGeneEffect.csv` (hundreds of MB) are not
  checksummed, so for them the timestamp alone decides: touching that file
  *would* rerun both steps.
- So "rerun if an input is newer than the output" is a simplification. In
  practice: newer **and** (for small files) different content.

### Task 3 — part 2: failure and recovery ✅

**Setup:** moved the table and PDF into `old/`, then replaced the compare rule's
command with one that always fails:
```python
    shell:
        # "python3 {input.script} --cohort BRCA --workers 1 KRAS PIK3CA"
        "false"
```

**Failure run** (`snakemake --cores 1`, 16:27):
```
reason: Missing output files: compare_dependency-BRCA.tsv; Code has changed since last execution
Command 'set -euo pipefail;  false' returned non-zero exit status 1.
Error in rule compare_dependency
...
WorkflowError: At least one job did not complete successfully.
```
- `compare_dependency` failed with exit status 1.
- `plot_dependency` **never started** (no `localrule plot_dependency:` block).
- No table and no PDF afterwards.

**Recovery:** `git checkout Snakefile` (restores the committed, working
version), then `snakemake --cores 1` (16:30): both steps ran, both outputs back:
```
203    Dec 11 16:30  compare_dependency-BRCA.tsv
17221  Dec 11 16:30  plot_dependency-BRCA.pdf
```

**Explanation:**
Snakemake judges each job only by the **exit status** of its shell command
(0 = success, anything else = failure). When `compare_dependency` exited
non-zero, Snakemake marked it failed, removed any output it may have left
(it could be incomplete), and did not start `plot_dependency`, because its
input could not be trusted. After restoring the command, the table was still
missing, so the rerun executed both steps and produced both outputs.

Snakemake prepends `set -euo pipefail;` to every shell command ("strict mode"),
so a failure anywhere in the command, even mid-pipe, fails the whole job.

**Failing vs. succeeding with wrong results:**
A command that **succeeds but writes incorrect results** looks exactly like a
correct run to Snakemake: exit status 0, output present and newer than its
inputs. Plotting runs on the wrong table, and later runs consider everything up
to date, so the error is never caught or redone automatically. Snakemake can
only detect failures that are signalled through a non-zero exit status.
Catching wrong results requires checks inside the scripts (validate inputs,
exit non-zero on implausible output) or explicit output checks.

*Concrete example:* `--cohort FAKE` would most likely not crash the comparison:
it keeps only LUAD lines, fits the model with zero comparison samples, and
exits 0 with a meaningless result. Snakemake only objected because the file
name then didn't match the declared output; had the script written that result
to the BRCA filename, it would have been accepted.

**Bonus observation:** `Code has changed since last execution` in the `reason:`
line. Snakemake stores each rule's shell command in `.snakemake/` and reruns a
job when the command changes, even if no file changed (the `code` rerun trigger).

---

## Mistakes during Task 3, part 2

**15. Broke the wrong rule first**
- *What:* put `--cohort FAKE` into the **plot** rule.
- *What happened:* the plot script looked for `compare_dependency-FAKE.tsv`,
  crashed with `FileNotFoundError`, exited 1, and Snakemake reported the error.
- *Why it didn't answer the task:* the plot is the last real step, so there was
  nothing downstream to watch being stopped.
- *Bonus lesson:* the rule declared `compare_dependency-BRCA.tsv` as input, but
  the script opened `compare_dependency-FAKE.tsv`. Snakemake never noticed the
  mismatch, because it never reads scripts; it only found out because the
  script crashed. Declarations must match real file use.
- *Lesson:* to show "failure stops downstream", break an **upstream** step, and
  use a command whose only behaviour is to fail (`false`), so nothing else is
  mixed into the result.

**16. Unterminated string again**
- *What:* `unterminated string literal` at line 12 while editing the `shell:` line.
- *Lesson:* same as #12. Check that every line with a string has an even
  number of `"`. Commit a working Snakefile before risky edits, so
  `git checkout Snakefile` can always restore it.

---

## Mistakes during Task 3

**13. Expected `touch` to force a rerun**
- *What:* `touch plot_dependency.py` → `Nothing to be done`.
- *Why:* small inputs are compared by content checksum, not only by timestamp
  (see Task 3 above).
- *Lesson:* to test "the script changed", make a real content change, e.g.
  `echo "# test change" >> plot_dependency.py`.

**14. Lost track of which test edits were still in place**
- *What:* the run I thought was experiment 2 was actually experiment 3, because
  `compare_dependency.py` still had a test comment and the plot script had
  already been restored.
- *How I noticed:* the `reason:` lines named `compare_dependency.py`, not
  `plot_dependency.py`; `git checkout` reported `Updated 0 paths`.
- *Lesson:* read the `reason:` lines, they say exactly what triggered each job.
  Check `git status` / `git diff` before and after each experiment, and restore
  test edits with `git checkout <file>`. Restoring a file is itself a change,
  so the next run reruns the affected steps once more.

---

### Task 4 — Blocking `sbatch` inside the rules ✅

**Change:** each rule's command now submits a Slurm job and waits for it:
```python
rule compare_dependency:
    ...
    shell:
        "sbatch --wait --chdir=$PWD --cpus-per-task=1 --mem=2G --time=00:10:00 --output=compare-%j.log --wrap='python3 {input.script} --cohort BRCA --workers 1 KRAS PIK3CA'"

rule plot_dependency:
    ...
    shell:
        "sbatch --wait --chdir=$PWD --cpus-per-task=1 --mem=1G --time=00:10:00 --output=plot-%j.log --wrap='python3 {input.plot_script} --cohort BRCA'"
```

| Option | Purpose |
|---|---|
| `--wait` | block until the job ends, then exit with the **job's** exit status |
| `--chdir=$PWD` | run in `analysis/`, so relative paths like `../data/` work |
| `--cpus-per-task=1` | 1 CPU (serial scripts, `--workers 1`) |
| `--mem`, `--time` | memory and time limit |
| `--output=compare-%j.log` | per-job log; `%j` becomes the job ID |
| `--wrap='...'` | the original command, run inside the job |

Quoting: double quotes around the whole `shell:` string, single quotes around
the `--wrap` command, so the inner quotes cannot end the outer string.

**Run 1:** `snakemake --cores 2 --forceall` (`--forceall` reruns every job even
though the outputs exist).

| Time | Event |
|---|---|
| 14:28:09 | compare submitted as job **682**; Snakemake waits |
| 14:28:52 | 682 finished, compare rule done |
| 14:28:52 | **only now** plot submitted as job **683** |
| 14:29:02 | 683 finished; all steps done |

`sacct -j 682,683 --format=JobID,JobName,State,ExitCode,AllocCPUS,ReqMem,Elapsed`:
```
682   wrap  COMPLETED  0:0  1  2G  00:00:27
683   wrap  COMPLETED  0:0  1  1G  00:00:03
```
Allocations match the requests (1 CPU, 2G / 1G). `ExitCode 0:0` = exit status 0,
no signal; this is the status `--wait` handed back to Snakemake.
`.batch` = the step running the `--wrap` command; `.extern` = Slurm bookkeeping.
`JobName = wrap` is Slurm's default for `--wrap` jobs (`--job-name=` would help).

Logs: `compare-682.log` shows two sampling runs (KRAS, PIK3CA, one after the
other). `plot-683.log` is empty: the plot script prints nothing on success.

**Monitoring with `squeue -u $USER`** (second terminal, during a `--cores 4`
run): first only job 684 (compare) was in the queue, later only 685 (plot).
They were never in the queue together.

**Overhead:** Snakemake waited 43 s for the compare step, but the job itself
ran 27 s. The rest is queueing, job start-up and `--wait` noticing the end.
For short jobs, Slurm's overhead is a large fraction of the run time (relevant
for Task 5: should downloads be Slurm jobs?).

**Why plain `sbatch` would return too early:** without `--wait`, `sbatch` only
*submits* the job and exits 0 immediately. Snakemake would treat the step as
finished, start plotting before the table exists, report missing output, and
a job failing later would never be noticed.

**How `--wait` passes failure on:** `sbatch --wait` blocks until the job ends,
then exits with the job's exit status. A failing script makes `sbatch` exit
non-zero, so Snakemake marks the rule failed and plotting does not start
(same mechanism as Task 3).

**Compared with `afterok` (Exercise 1):** with `afterok`, *Slurm* enforces the
order: both jobs are submitted at once and the second waits in the queue. With
`--wait`, *Snakemake* enforces the order: the plot job is not even submitted
until the compare job has succeeded.

**`--cores 2` vs `--cores 4`:** run back to back, both runs gave identical
timings:

| Run | compare | plot | Total |
|---|---|---|---|
| `--cores 4` (686/687) | 42 s | 10 s | 52.29 s |
| `--cores 2` (688/689) | 42 s | 10 s | 52.29 s |

- `--cores` limits how many rule commands Snakemake runs (or waits on) **at the
  same time on the login node**. Here each slot only holds a waiting `sbatch`.
- `--cpus-per-task` decides how many CPUs each Slurm job gets on the compute
  node (1 in every run, `AllocCPUS = 1`).
- The two steps never overlap, whatever `--cores` is: the plot needs the
  compare step's output.

Analogy: Snakemake is a kitchen manager. `--cores` = how many orders it can
wait on at once; `--cpus-per-task` = how many hands each cook gets; the
dependency = you can't plate a dish before it is cooked.

---

## Mistakes during Task 4

**17. Thought Task 4 needed a YAML file**
- *Lesson:* the YAML profile is Task 7. In Task 4 every Slurm setting is
  written directly as `sbatch` options in `shell:`. Each task fixes a weakness
  of the previous one: sbatch by hand (4) → executor (6) → profile (7).

**18. IndentationError at `shell:`**
- *What:* `unindent does not match any outer indentation level` at `shell:`.
- *Lesson:* every keyword inside a rule (`input:`, `output:`, `shell:`) needs
  the same indentation: 0 spaces for `rule`, 4 for keywords, 8 for content.

**19. Pasted several commands at once and misread the output**
- *What:* ran `snakemake ...`, `squeue ...` and `cat *.log` in one paste.
- *Why it misled me:* the commands run one after another, so `squeue` only ran
  after Snakemake had finished (empty queue), and `cat compare-*.log` printed
  every old log from Exercise 1 as well.
- *Lesson:* run monitoring commands (`squeue`) in a **second terminal** while the
  workflow runs. Read logs by job ID (`cat compare-682.log`), or move old logs
  out of the way first.

**20. Thought `--cores 4` made the job faster**
- *What:* the second compare job ran 13 s instead of 27 s, and I credited
  `--cores 4` and "splitting the math between cores".
- *Why that was wrong:* `--cores` never reaches the Slurm jobs (each still had
  1 CPU), and the script is serial (`--workers 1`). The sampling itself took the
  same 1–2 s per gene. The likely cause is **file caching**: the large CSV was
  still in memory from the first run. Running both settings back to back gave
  identical times (52.29 s each).
- *Lesson:* before trusting a difference, check whether the thing I changed
  could even have caused it. One run per setting is not evidence; the first
  run is often slower ("cold cache"). Repeat runs and compare under the same
  conditions.
- Parallel speed-up needs two things: work that can be split, and a program
  that actually splits it. That comes in Task 8 (`threads: 2`, `--workers 2`).

**What confused me here, and what finally made it click**
- I mixed up two different "CPU" settings. Both sound like "how many cores
  I use", but they act on **different machines**:
  - `--cores` belongs to **Snakemake on the login node**: how many jobs it may
    run or wait on at once.
  - `--cpus-per-task` belongs to **each Slurm job on the compute node**: how
    many CPUs that job actually gets.
- Because the second run happened to be faster, I took it as proof that more
  cores helped. That made the wrong idea feel confirmed.
- What helped: the kitchen picture (manager vs. cook's hands), and then
  running both settings back to back. Seeing **52.29 s in both runs** showed
  me directly that `--cores` changed nothing here.
- Takeaway for my own work: when I change a setting, first ask *which machine
  or program does this setting actually reach?* If it can't reach the thing
  that got faster, it isn't the cause.

---

### Task 5 — Downloading as a module (in progress)

**Big picture:** before Task 5 the CSVs had to be downloaded by hand
(`make -C ../data check`). Now downloading and verification are part of the
workflow, so one `snakemake` run goes from nothing to the PDF:
```
[download + verify] → CSVs → [compare] → table → [plot] → PDF
```

#### Part A — download rules in `data/Snakefile` ✅

Translated from `data/Makefile`:

| Make | Snakemake |
|---|---|
| target `Model.csv:` | rule with `output: "Model.csv"` |
| command under the target | `shell:` |
| `$@` (the target) | `{output}` |
| `all: $(FILES)` | `rule all:` with `input:` |
| `.DELETE_ON_ERROR` | automatic: outputs of failed jobs are removed |

```python
workdir: workflow.basedir

rule all:
    input:
        "Model.csv",
        "CRISPRGeneEffect.csv",

rule download_model:
    input:
        "md5sums.txt"
    output:
        "Model.csv"
    shell:
        """
        curl --fail --location --retry 3 --output {output} https://ndownloader.figshare.com/files/51065297
        grep {output} {input} | md5sum --check
        """

rule download_effect:
    input:
        "md5sums.txt"
    output:
        "CRISPRGeneEffect.csv"
    shell:
        """
        curl --fail --location --retry 3 --output {output} https://ndownloader.figshare.com/files/51064667
        grep {output} {input} | md5sum --check
        """
```

Design decisions:
- **Snakemake doesn't download anything itself.** It runs the command in
  `shell:` (here `curl`), exactly like `python3` in the analysis rules.
- **One rule per file**, like one target per file in the Makefile. That allows
  re-running one download alone (Part C) and running both at once (Part E).
- **`curl --fail`** turns a server error into a non-zero exit status, instead of
  saving an error page as if it were the file.
- **Checksum per file:** `md5sum --check md5sums.txt` would check *both* files,
  so the `Model.csv` rule could fail because of the other file (missing, or
  half-written by the parallel rule). `grep {output} {input}` picks only this
  file's line and pipes it to `md5sum --check`.
- **`md5sums.txt` is an input:** the command reads it, and if the expected
  checksums ever change, Snakemake re-downloads.
- **Download first, then check:** the check needs the downloaded file. With a
  triple-quoted multi-line `shell:`, Snakemake's `set -euo pipefail` stops at
  the first failing line, so a failed `curl` skips the check and a `FAILED`
  check fails the rule (the bad file is then deleted).
- **`workdir: workflow.basedir`:** `workflow.basedir` = the folder containing
  this Snakefile (`data/`). The module then works inside `data/` wherever it is
  started from (standalone use).
- Alternative (optional in the task): `ensure(output, md5=...)` lets Snakemake
  check the hash itself, but the hash then has to be written in the Snakefile
  instead of read from `md5sums.txt`.

Test: `snakemake --cores 1 --forcerun download_model` (in `data/`) downloaded
only `Model.csv` (630 KB) and printed `Model.csv: OK`. `--forcerun <rule>`
forces only that rule; the large matrix was not downloaded again.

First dry run in `data/` said: *"2 jobs have missing provenance/metadata"*. The
CSVs were created by `make`, not by Snakemake, so there was no record in
`.snakemake/`. Harmless.

#### Part B — importing the module into `analysis/Snakefile` ✅ (dry runs)

```python
rule all:
    input:
        "plot_dependency-BRCA.pdf"

module data:
    snakefile: "../data/Snakefile"
    prefix: "../data"

use rule * from data as data_*

# compare_dependency and plot_dependency unchanged
```

**The problem it solves:** the same file has two names. From `data/` it is
`Model.csv`; from `analysis/` it is `../data/Model.csv`. Rules only connect
through identical paths, so without help the chain would break.

**Two different paths:**

| | Points to | Value |
|---|---|---|
| `snakefile:` | where the module's **code** is (one file) | `../data/Snakefile` |
| `prefix:` | a folder put in front of the module's **input/output paths** | `../data` |

**`use rule * from data as data_*`:** imports every rule of the module and
renames it (`download_model` → `data_download_model`), so names don't clash.

**Placement matters:** the import comes *after* `rule all`. The module has its
own `rule all`; imported first, it (`data_all`) would become the default target
and the workflow would only download.

**Forced dry run** (`--dry-run --forceall`) showed the whole chain, 5 jobs:
`data_download_model`, `data_download_effect`, `compare_dependency`,
`plot_dependency`, `all`. The imported paths matched the analysis inputs:

| In `data/Snakefile` | Imported into the analysis |
|---|---|
| `input: md5sums.txt` | `input: ../data/md5sums.txt` |
| `output: Model.csv` | `output: ../data/Model.csv` |

**Normal dry run:** no downloads (both CSVs exist, so existing data is reused).
Comparison planned with `reason: Updated input files: ../data/CRISPRGeneEffect.csv`.
- `Model.csv` had just been re-downloaded (newer timestamp) but was **not**
  listed: it is < 1 MB, same content, same checksum → not counted as changed
  (Task 3 checksum rule, confirmed).
- `CRISPRGeneEffect.csv` *was* listed, which led to the incident below.

#### Real incident: a half-downloaded matrix

- `ls -l --time-style=full-iso` showed `CRISPRGeneEffect.csv` modified at
  15:58:29, although no download rule had run for it. Size 253,431,808 bytes,
  an exact multiple of 4096: a hint of a cut-off file.
- `md5sum --check md5sums.txt` → `CRISPRGeneEffect.csv: FAILED`.
  At 15:52 the same check had said `OK`.
- Cause: I had run a command by accident and stopped it with Ctrl+C while it
  was re-downloading the matrix. The partial file stayed under the real name.
- Fix: `snakemake --cores 1 --forcerun download_effect` → re-downloaded and
  verified (`OK`). Analysis results were unaffected: the table (14:47) had been
  computed before the damage.

**Why this matters (this is Part C in real life):** to Snakemake, the damaged
file simply *existed*, so it counted as up to date. The planned analysis run
would have read it without any warning. The checksum inside a download rule
only protects a file *while that rule runs*; it does not recheck existing files.

#### Part C — when are checksums checked? ✅

**The distinction:** verification inside a download rule runs **only when that
rule executes**. Before deciding what to run, Snakemake only checks whether an
output exists and whether it is older than its inputs. It never rechecks the
*content* of an existing, up-to-date file.

| What Snakemake checks before deciding | Checked? |
|---|---|
| Does the output exist? | yes |
| Is it older than its inputs (`md5sums.txt`)? | yes |
| Is its content correct? | **no**, only inside the rule, when it runs |

*Snakemake's own small-file checksums (Task 3) compare a file with its
**previous** version (did it change?), not with an **expected** value (is it
right?).*

**Experiment** (constraints: don't edit `md5sums.txt`, don't re-download the
large matrix):
1. In `data/Snakefile`, `download_model` only, replaced the source of the
   expected hash. `md5sum --check` just reads `<hash>  <filename>` lines from
   the pipe, so `echo` can supply a fake one:
   ```python
           # grep {output} {input} | md5sum --check
           echo "00000000000000000000000000000000  {output}" | md5sum --check
   ```
2. From `data/`: `snakemake --cores 1 --forcerun download_model`
   ```
   100  630k  ...                      ← download succeeded
   Model.csv: FAILED
   md5sum: WARNING: 1 computed checksum did NOT match
   ... returned non-zero exit status 1.
   Error in rule download_model
   Removing output files of failed job download_model since they might be corrupted:
   Model.csv
   ```
3. Restored the `grep` line. `Model.csv` was missing, so a plain
   `snakemake --cores 1` re-downloaded it → `Model.csv: OK`;
   `md5sum --check md5sums.txt` → both `OK`.

**What happened, step by step:** `curl` succeeded (exit 0) → `md5sum` compared
the expected hash (32 zeros) with the real one → mismatch, exit 1 →
`set -euo pipefail` made the whole command fail → Snakemake failed the rule →
and removed `Model.csv` as untrustworthy.

**Takeaways:**
1. A failed check fails the rule, even though the download itself succeeded.
2. Snakemake deletes the output of a failed job, so a bad file can't quietly
   stay and be used later.
3. The check can't tell *which* side is wrong. Here the file was fine and the
   expectation was wrong; in practice it is usually the file.
4. I had to **force** the rule to make the check happen at all. Without
   `--forcerun`, Snakemake would have seen an existing `Model.csv` and run nothing.
5. One rule per file made it possible to test `Model.csv` alone, without
   touching `md5sums.txt` or the 250 MB matrix.

**Contrast with my Ctrl+C incident:**

| | Ctrl+C incident | Part C experiment |
|---|---|---|
| File | actually broken | actually fine |
| Did a check run? | no: file existed, no rule ran | yes: rule forced, check ran |
| Result | silently kept, would have been used | rule failed, file removed |

**Is this a flaw?** No, a trade-off. Snakemake answers *"is this file out of
date?"* cheaply on every run. Recomputing checksums of hundreds of GB on every
run (including dry runs) would be far too slow. So it trusts any file produced
by a successful job, and correctness is checked once, at creation, by the rule
that makes the file. The gap is files changed *outside* the workflow (like my
Ctrl+C). Options when repeated checks matter: a separate verify rule, or
`ensure(..., md5=...)`, which checks the output right after the job.

#### Part D — should downloading be a Slurm job? ✅

**Answer: no.**
- **Network-bound, not compute-bound.** A download is limited by network
  bandwidth, not by CPU or memory. Slurm hands out CPUs and memory, so a
  compute node gives a download nothing useful.
- **Queueing overhead.** In Task 4, Snakemake waited 43 s for a 27 s compare
  job (~16 s overhead). `Model.csv` (630 KB) downloads in under a second, so
  the overhead would be many times the work itself.
- **Network access.** On many clusters, compute nodes have no internet access,
  so a download job could fail outright.
- **Course policy:** *[fill in from the course material: downloads on the
  submission host]*. A download is light on CPU and memory, so the usual
  "don't run heavy work on the login node" concern doesn't really apply,
  unlike the MCMC fits.

**Change:** both download rules in `data/Snakefile` now have
```python
rule download_model:
    localrule: True
    ...
```
Dry runs in `data/` and `analysis/` still work ("Nothing to be done").

**What `localrule: True` does:** "always run this rule on the machine running
Snakemake, never send it to the cluster."
- With local execution (`snakemake --cores N`), every rule already runs locally,
  so nothing changes. That is why the logs said `localrule compare_dependency`.
- With the Slurm executor (Task 6), *every* rule is submitted as a Slurm job by
  default. `localrule: True` is the exception: downloads stay on the login node.
- It belongs in the module itself, so anyone importing it, on any cluster,
  gets this behaviour automatically. (Older equivalent: a top-level
  `localrules: download_model, download_effect`.)

#### Part E (optional) — skipped
Showing real concurrency would mean re-downloading the 250 MB matrix, which the
task says to avoid. In words: the two download rules don't depend on each other,
so with `--cores 2` or more Snakemake can run both at once (each download is
still one whole job; `--cores` doesn't split a download). Compare and plot can
never overlap, because the plot needs the table. Whether two parallel downloads
are faster depends on the network, since they share the same connection.

---

### Task 6 — The Slurm executor ✅

**Idea:** in Task 4 I submitted Slurm jobs by hand (`sbatch --wait` inside each
rule). In Task 6 Snakemake does it itself via the **Slurm executor plugin**.

| | Task 4 (by hand) | Task 6 (executor) |
|---|---|---|
| Rule commands | `sbatch --wait ... --wrap='python3 ...'` | plain `python3 ...` |
| Resources | typed as `sbatch` options | rule settings `threads`, `mem_mb`, `runtime` |
| Who submits jobs | my command | Snakemake |
| Who tracks them | one blocked `sbatch --wait` per job | Snakemake directly (job IDs, `squeue`) |
| Running locally instead | rewrite every rule | just run without `--executor slurm` |

**Plugin:** already installed. `snakemake --help | grep -A3 -- '--executor'`
listed `{slurm, slurm-jobstep, local, dryrun, touch}`. Since Snakemake 8, running
jobs anywhere but locally is handled by separate executor plugins.
Note: the cluster has two Snakemakes (system one in `/usr/local/bioinf/...` and
the one in my `exercises` env). A plugin must be installed in the same
environment as the Snakemake that uses it. My runs now use
`~/.conda/envs/exercises/bin/snakemake` (9.27.2), so keep `exercises` activated.

**What a "rule" is:** one step of the workflow, a block starting with
`rule <name>:`. Inside are settings answering questions about the step:
`input` (what it needs), `output` (what it makes), `shell` (which command), and
now `threads` / `resources` (what resources it needs). These keywords are
documented on the Snakemake "Rules" page (sections *Threads* and *Resources*,
incl. *Standard Resources* with `mem_mb` and `runtime`) and in the Slurm
executor docs. The task names them but doesn't explain them; the docs do.

**The two rules now:**
```python
rule compare_dependency:
    input:
        model="../data/Model.csv",
        gene_effect="../data/CRISPRGeneEffect.csv",
        script="compare_dependency.py",
    output:
        "compare_dependency-BRCA.tsv"
    threads: 1
    resources:
        mem_mb=2048,
        runtime=5,
    shell:
        "python3 {input.script} --cohort BRCA --workers 1 KRAS PIK3CA"

rule plot_dependency:
    input:
        table="compare_dependency-BRCA.tsv",
        plot_script="plot_dependency.py",
    output:
        "plot_dependency-BRCA.pdf"
    threads: 1
    resources:
        mem_mb=1024,
        runtime=5,
    shell:
        "python3 {input.plot_script} --cohort BRCA"
```

| Task 4 `sbatch` option | Task 6 setting | Unit |
|---|---|---|
| `--cpus-per-task=1` | `threads: 1` | CPUs |
| `--mem=2G` / `--mem=1G` | `mem_mb=2048` / `1024` | MB |
| `--time=00:05:00` | `runtime=5` | minutes |

**Why these values:**
- `threads: 1`: both scripts are serial (`--workers 1`; the plot is one figure).
- `mem_mb` 2048 / 1024: from the Exercise 1 solution. Compare loads the large
  matrix and PyMC; plot only reads a 203-byte table. (`sacct ... MaxRSS` shows
  the peak memory really used, to check them with data.)
- `runtime=5`: the Exercise 1 solution's value; measured run times were
  13–35 s. `runtime` limits run time only, not time waiting in the queue.
- Trade-off: too little → Slurm kills the job (`OUT_OF_MEMORY` / `TIMEOUT`);
  too much → longer queue waits and blocked resources. Aim for real need plus
  a margin.

**Account and partition:**
- *Account* = who pays for the job; *partition* = which queue / group of nodes.
- `sacctmgr show associations user=$USER` returned an empty table.
  `sacct -j 682 --format=JobID,Account,Partition` showed my Task 4 job ran with
  **no account** in partition **`standard`**. The course slide's example also
  sets only a partition, so I passed only `slurm_partition=standard`.
- `--default-resources` = settings added to every rule's resources, given on
  the command line because they belong to *this cluster*, not to the step.

**Course slide note** ("Course VM maybe requires"):
- `--slurm-status-command squeue`: check job status with `squeue` instead of
  `sacct` (the cluster's `sacct` didn't behave as the plugin expects).
- `--slurm-init-seconds-before-status-checks 5`: first status check after 5 s,
  so short jobs aren't left waiting.

**Run** (after moving only the table and PDF into `old/`):
```bash
snakemake --executor slurm --jobs 1 \
  --default-resources slurm_partition=standard \
  --slurm-status-command squeue \
  --slurm-init-seconds-before-status-checks 5
```
- The dry run listed per job:
  `resources: ... mem_mb=2048, ... slurm_partition=standard, runtime=5`, i.e. the
  rule settings and the command-line default combined. (`mem_mib`, `disk_mb`
  etc. are other units and built-in defaults.)
- Before moving the outputs, the reason was `Code has changed since last
  execution`: the `shell:` command changed from `sbatch ...` to `python3 ...`.
- Real run: `compare_dependency` → **Slurm job 693**; after it finished,
  `plot_dependency` → **job 694**; `localrule all` ran locally. No downloads
  (data in place). Total 1:10.
- Labels: compare and plot now appear as `rule` (sent to Slurm), only `all` as
  `localrule` (no command, nothing to send). Downloads would stay local thanks
  to `localrule: True`.
- *"No SLURM account given, trying to guess ... Unable to guess ... Trying to
  proceed without."*: harmless; the cluster has no accounts.
- Logs: `.snakemake/slurm_logs/rule_compare_dependency/693.log` and
  `.../rule_plot_dependency/694.log`, organised by the executor.
  **But after the run the folder was gone:** the executor deletes the logs of
  *successful* jobs by default (only failed jobs keep theirs; kept logs are
  also cleaned up after 10 days). Reason: big workflows run thousands of jobs,
  and only failed logs are usually read. Ways to inspect anyway: watch them
  *during* the run (`tail -f .snakemake/slurm_logs/rule_*/*.log`), keep them
  with `--slurm-keep-successful-logs`, or read Snakemake's own run log
  (`.snakemake/log/<date>.snakemake.log`), which is kept and lists job IDs,
  resources and completion. Hidden folders (`.snakemake`) need `ls -a`.

**`sacct -j 693,694`:**

| Rule setting | sacct column | 693 (compare) | 694 (plot) |
|---|---|---|---|
| `threads: 1` | AllocCPUS | 1 | 1 |
| `mem_mb=2048` / `1024` | ReqMem | 2G | 1G |
| `runtime=5` | Timelimit | 00:05:00 | 00:05:00 |
| `slurm_partition=standard` | Partition | standard | standard |

Both `COMPLETED`, `0:0`. New compared with Task 4:
- `JobName` = the Snakemake **run ID** (`fef7f606-...`), shared by all jobs of
  one run (Task 4: every job was `wrap`).
- An extra step `693.0 python3.12`: the executor starts the command inside the
  job as a separate job step (`srun`), so Slurm records the Python process
  itself (26 s of the 35 s job).

**Discussion answers:**
1. *Advantages over `sbatch --wait` in the rules:*
   - The rules no longer decide **where** they run. The same Snakefile runs on
     Slurm (`--executor slurm`) or locally (`--cores 1`), chosen on the command
     line. With Task 4's rules, running locally means rewriting every rule.
   - Resources are Snakemake settings, not text in a command: Snakemake shows
     them and can override them without editing rules (command line, profile).
   - Simpler rules: plain commands, no nested quotes, no `--chdir`, `--output`,
     `--wrap`.
   - Logs organised automatically per rule and job ID.
   - (Choosing local vs. Slurm per rule was already possible in Task 4:
     downloads were plain `curl`. Not the new part.)
2. *Both enforce compare → plot. What does the executor add?* It changes **who
   watches the jobs**. Task 4: one blocked `sbatch --wait` process per job on
   the login node; Snakemake only saw "command still running". Task 6:
   Snakemake itself submits, knows the Slurm job IDs, and polls their status
   (`squeue`). It tracks remote jobs directly, with no blocked process per job,
   and knows which job belongs to which rule.
3. *Why wouldn't more `--jobs` make the chain parallel?* `--jobs` is only the
   maximum number of simultaneous Slurm jobs. The plot needs the table, so only
   one step is ever ready at a time. More slots can't change a dependency.

**Kitchen picture:** Snakemake is still the manager. Task 4: it sent an
*assistant* (`sbatch --wait`) with each order, who stood in the kitchen until
the dish was done; the manager only knew "assistant not back yet", and each
waiting assistant used one of its slots. Task 6: the manager places orders
itself, notes the order numbers (job IDs), and checks the order board itself
(`squeue`). The cooks and their hands (`threads`) didn't change.

### Task 7 — Profile ✅

**Idea:** a profile is a file holding command-line options. `snakemake --profile
profiles/slurm` replaces the six-line Task 6 command. Snakemake looks for a file
called exactly `config.yaml` inside the folder given to `--profile`
(`mkdir -p profiles/slurm` creates both folders).

**`analysis/profiles/slurm/config.yaml`:**
```yaml
executor: slurm
jobs: 1
slurm-status-command: squeue
slurm-init-seconds-before-status-checks: 5
slurm-keep-successful-logs: true  # otherwise logs of successful jobs are deleted (why Task 6 had none)

default-resources:
    slurm_partition: standard
    mem_mb: 2048
    runtime: 5

set-resources:
    plot_dependency:
        mem_mb: 1024

set-threads:
    compare_dependency: 1
    plot_dependency: 1
```

**Translation rule:** command line `--name value` → YAML `name: value`; on/off
switches → `name: true`. One-off flags (`--forcerun`, `--dry-run`) stay on the
command line, not in the profile.

**Structure:**
- **Top level:** Snakemake and executor settings (`executor`, `jobs`, the
  `slurm-...` options). These describe how the *executor behaves*, so they are
  *not* resources.
- **`default-resources`:** what *every* job requests (partition, memory, time).
- **`set-resources`:** exceptions for a named rule; list only what differs.
  The name must be the exact rule name from the Snakefile (the slide's `align`
  was its own example rule).
- **`set-threads`:** CPUs per rule, `rule_name: number` (nothing nested).

For the experiment, `threads:` and `resources:` were removed from both rules, so
the profile was the only source.

**Runs:**
- First dry run: *"Using profile profiles/slurm..."* but *"Nothing to be
  done"*. Removing resource settings from rules does **not** trigger reruns:
  the "code changed" check watches the `shell:` command, and resources describe
  *how* a job runs, not *what* it computes (same as `localrule: True` in Task 5).
- After moving only the table and PDF aside, the dry run showed
  compare `mem_mb=2048, runtime=5, slurm_partition=standard` (all defaults) and
  plot **`mem_mb=1024`** (exception) with the rest from the defaults.
  (`disk_mb=<TBD>`: estimated from input size, not known before the input exists.)
- Real run `snakemake --profile profiles/slurm`: compare → job **695**,
  plot → job **696**. No downloads (data in place).

**`sacct -j 695,696`:**

| | 695 (compare) | 696 (plot) | From |
|---|---|---|---|
| AllocCPUS | 1 | 1 | `set-threads` |
| ReqMem | 2G | **1G** | `default-resources` / `set-resources` |
| Timelimit | 00:05:00 | 00:05:00 | `default-resources` |
| Partition | standard | standard | `default-resources` |

Same allocations as Task 6, but every value now came from `config.yaml`.

**Two kinds of logs:**

| Log | Written by | Where | Contains |
|---|---|---|---|
| Run log | Snakemake on the login node | `.snakemake/log/<date>.snakemake.log` | the whole run: jobs, job IDs, resources, order |
| Job log | each Slurm job | `.snakemake/slurm_logs/rule_<name>/<jobid>.log` | the job's own output (PyMC sampling) |

**Inside a job (from `695.log`):** the executor starts a **second Snakemake** on
`compute-01` (`--executor slurm-jobstep`, `--allowed-rules compare_dependency`),
which runs the rule's command. That is the extra `695.0 python3.12` step in
`sacct`. The profile settings are passed to it base64-encoded, e.g.
`bWVtX21iPTIwNDg=` = `mem_mb=2048`, `cGxvdF9kZXBlbmRlbmN5Om1lbV9tYj0xMDI0` =
`plot_dependency:mem_mb=1024`. `srun: error: Ignoring ControlMachine ...` is a
harmless Slurm configuration warning.

**Discussion: what belongs in the profile, and what in a rule?**

The one test: *"If I gave this workflow to a colleague on a different cluster,
would this setting have to change?"*
- **No** → it describes **the step** → **rule**
- **Yes** → it describes **the place** → **profile**

| Setting | Where | Why |
|---|---|---|
| compare `mem_mb=2048`, plot `mem_mb=1024` | rule | depends on the data and program, the same on any cluster |
| `threads` | rule | how many CPUs the script uses; in Task 8 the command uses `{threads}` |
| `runtime` | rule (default) | the work is the same everywhere; slower sites can override |
| `executor`, `jobs` | profile | how you run it here |
| `slurm_partition`, account | profile | site-specific names |
| `slurm-status-command`, `slurm-init-...`, `slurm-keep-...` | profile | quirks / preferences of this cluster |
| site exceptions ("give compare more memory here") | profile (`set-resources`) | overrides the rule without editing the Snakefile |

- *Why not everything in the YAML?* A profile is written per cluster by
  whoever runs it there. If a step's needs only live in *my* profile, a
  colleague writing *their* profile doesn't know them (compare could be killed
  for lack of memory), and running locally without a profile has nothing at
  all. Rules travel with the workflow, so their needs are never lost.
- *Memory need vs. availability:* the memory a step **needs** doesn't change
  with the cluster, but it **does** change with input size, threads/workers
  and (slightly) software versions, all of which the rule knows. How much a
  node **has**, and the site's limits, is site-specific (profile).
- *Same memory/runtime for calculation and plotting?* No. Compare is heavy
  (large matrix, PyMC), plot is light; 2 GB for both wastes resources, 1 GB for
  both risks killing compare. Both are short, so the same 5 min runtime is fine.
- *Where do thread counts and input-dependent memory go?* In the rule: the
  command uses the thread count, and only the rule knows its inputs, so only it
  can compute memory from their size. A profile only holds fixed numbers.
- *What I'd keep after the experiment:* move `threads` and `mem_mb` (and a
  default `runtime`) back into the rules; keep executor, jobs, partition and
  the Slurm options in the profile; use `set-resources` only for site overrides.
- *Why this helps others:* on another cluster, they only write a new profile;
  locally, they need none (`snakemake --cores N`). Either way the rules still
  say what each step needs.

Cooking picture: the **rule** is the recipe ("3 eggs, 40 min", true in any
kitchen); the **profile** is my kitchen's notes ("left oven, one cake at a
time"). The notes may say "use 4 eggs here", but the recipe must still say how
many eggs it needs.

### Task 8 — Two contrasts with wildcards ✅

**What a wildcard is:** a blank in a filename pattern that Snakemake fills in.
`compare_dependency-{cohort}.tsv` is written once and can make
`compare_dependency-BRCA.tsv`, `compare_dependency-LUSC.tsv`, ... (like a form
letter "Dear {name}").

**How it works:**
1. Snakemake turns the output pattern into a search pattern:
   `compare_dependency-{cohort}.tsv` → `compare_dependency-(.+)\.tsv`.
2. A requested file is matched against it; the part in the blank becomes the
   value: `compare_dependency-LUSC.tsv` → `wildcards.cohort = "LUSC"`.
3. That value is filled in everywhere in the rule: `{cohort}` in input/output
   paths, `{wildcards.cohort}` in `shell:` (same style as `{input.script}`).
- The value always comes from a **requested filename**. Every wildcard in
  `input:` must also be in `output:`.
- Matching is on the **whole** filename, so leftovers like
  `no_command_line_compare_dependency-BRCA.tsv` or `w1-BRCA.tsv` never match.

**`expand()` = pattern + list.** The pattern holds what stays the same; the
list holds only what changes:
```
expand("plot_dependency-{cohort}.pdf", cohort=["BRCA", "LUSC"])
→ plot_dependency-BRCA.pdf, plot_dependency-LUSC.pdf
```
`expand()` creates the concrete filenames; the wildcards pick the values back
out of them. The name in `expand()` (`cohort=`) must equal the wildcard name.

**Final `analysis/Snakefile`:**
```python
workdir: workflow.basedir

COHORTS = ["BRCA", "LUSC"]

rule all:
    input:
        expand("compare_dependency-{cohort}.tsv", cohort=COHORTS),
        expand("plot_dependency-{cohort}.pdf", cohort=COHORTS),

module data:
    snakefile: "../data/Snakefile"
    prefix: "../data"

use rule * from data as data_*

rule compare_dependency:
    input:
        model="../data/Model.csv",
        gene_effect="../data/CRISPRGeneEffect.csv",
        script="compare_dependency.py",
    output:
        "compare_dependency-{cohort}.tsv"
    threads: 2
    shell:
        "python3 {input.script} --cohort {wildcards.cohort} --workers {threads} KRAS PIK3CA"

rule plot_dependency:
    input:
        table="compare_dependency-{cohort}.tsv",
        plot_script="plot_dependency.py",
    output:
        "plot_dependency-{cohort}.pdf"
    shell:
        "python3 {input.plot_script} --cohort {wildcards.cohort}"
```

**Profile changes:** `jobs: 2`, and the `set-threads` section deleted. A
profile's `set-threads` would **override** the rule's `threads: 2`, and because
the command uses `{threads}`, the script would silently get `--workers 1`. This
is the Task 7 conclusion in action: the thread count belongs in the rule. The
plot rule has no `threads:`, so it uses the default 1.

**Threads and workers must match:**

| | Effect |
|---|---|
| `threads: 2`, `--workers 1` | Slurm gives 2 CPUs, one sits idle |
| `threads: 1`, `--workers 2` | 2 fits compete for 1 CPU |
| `threads: 2`, `--workers {threads}` | always in sync; the number is written once |

**Dry-run quirk:** `snakemake --profile profiles/slurm --dry-run -p` printed
`--workers 1`. Not a bug in my files: in a dry run without `--cores`, Snakemake
sets the available cores to 1 (`cli.py`: `if args.dryrun or args.touch:
args.cores = 1`) and scales threads down for the preview. With `--cores 2` the
dry run showed `--workers 2`; the real run showed `threads: 2`, and `sacct`
showed `AllocCPUS 2`.

**Leftovers:** the Exercise 1 files `compare_dependency-LUSC.tsv` and
`plot_dependency-LUSC.pdf` had *exactly* the workflow's output names, so
Snakemake treated them as its own (`reason: Updated input files` instead of
`Missing output files`). Moved into `old/`.

**Run** (`snakemake --profile profiles/slurm`), watched with
`watch -n 2 squeue -u $USER` (`watch` reruns a command every 2 s, a live view):
```
721  standard  afb05571  R  0:18  compute-01
722  standard  afb05571  R  0:18  compute-01
```
**Two comparison jobs running at the same time** (BRCA and LUSC), each with
2 CPUs → 4 fits in parallel = the task's maximum. Possible because the cohorts
are independent (unlike compare → plot) and `jobs: 2` allows two Slurm jobs.
Each plot job started as soon as *its own* cohort's table was ready.

`sacct -j 721,722`: both `COMPLETED`, **AllocCPUS 2**, ReqMem 2G, 24 s / 28 s.
`MaxRSS` was empty: this cluster doesn't record per-job memory use, so peak
memory couldn't be verified. Both completed (not `OUT_OF_MEMORY`) within 2 GB.

All four outputs created at 10:13 (BRCA and LUSC tables and plots).

**Deleting one table** (`rm compare_dependency-LUSC.tsv`):
Prediction: LUSC compare and LUSC plot rerun, BRCA untouched. Confirmed:

| Job | Reran? | `reason:` |
|---|---|---|
| compare LUSC | yes (job 725) | `Missing output files: compare_dependency-LUSC.tsv` |
| plot LUSC | yes (job 726) | `Input files updated by another job: compare_dependency-LUSC.tsv` |
| compare BRCA | no | output exists and is up to date |
| plot BRCA | no | its input (BRCA table) unchanged |

**Explanation:** the workflow has two independent branches:
```
compare (BRCA) ──► plot (BRCA)        untouched
compare (LUSC) ──► plot (LUSC)        missing table → both rerun
```
The LUSC compare job reruns because its output is missing; the LUSC plot
reruns because its input is recreated (a change reruns everything downstream,
Task 3). BRCA doesn't depend on the LUSC table, so nothing there reruns.
"Downstream" means only what **depends on** the changed file, not everything
later in the workflow. Both jobs carried `wildcards: cohort=LUSC`: the same two
rules, rerun only for that value.

Executor logs are now sorted per wildcard value:
`.snakemake/slurm_logs/rule_compare_dependency/LUSC/725.log`.

---

## Mistakes during Task 5

**21. Tried one rule with both downloads**
- *What:* two outputs and two `shell:` strings in one rule.
- *Why it failed:* `shell:` takes one string, and one rule can't re-download a
  single file alone or run the downloads side by side.
- *Lesson:* one rule per output file, mirroring one Make target per file.

**22. Kept Make's `$@`, then wrote `{output.download_model}`**
- *What:* `--output $@` (Make syntax, means nothing to Snakemake), then a
  label that didn't exist.
- *Lesson:* `{output}` = the rule's output. `{output.name}` only works if the
  output has a label (`name="file"`); labels are for rules with several files.
  `-p` (print shell commands) in a dry run shows the exact command that would
  run: `snakemake --dry-run --forceall -p --cores 1`.

**23. Edits not saved, so the dry run kept showing the old command**
- *Lesson:* check the editor tab (● = unsaved) and which `Snakefile` is open;
  there are now two. `grep -A1 'shell' Snakefile` shows what is really on disk.

**24. Interrupted a download with Ctrl+C**
- *What:* left a truncated `CRISPRGeneEffect.csv` that still looked normal.
- *Lessons:*
  - Never trust a file just because it exists; verify it (`md5sum --check`),
    especially after an interruption.
  - Plain `curl` writes straight into the final file; a robust pattern is to
    download to a temporary name and rename only when complete
    (`curl -o X.part ... && mv X.part X`). The repo's `.gitignore` already
    lists `*.part` / `*.tmp` for this.
  - Read `reason:` lines critically: a "changed" input I never changed was
    the first clue.

**25. `--forcerun download_model` from `analysis/` → `MissingRuleException`**
- *Why:* `use rule * from data as data_*` renamed the imported rules. In the
  analysis workflow the rule is `data_download_model`.
- *Lesson:* run module rules in the module's own folder with their original
  names (standalone use, thanks to `workdir: workflow.basedir`), or use the
  renamed name from the analysis.

**26. Thought `echo {output} {input}` would work like `grep {output} {input}`**
- *Why it's different:* `grep PATTERN FILE` *opens* the file and prints the
  matching line. `echo` just prints its arguments as text and opens nothing.
  `{output} {input}` is grep's argument order, not the checksum-line format.
- *Lesson:* `md5sum --check` reads lines of the form `<hash>␣␣<filename>`. With
  `echo` I have to type such a line myself: `echo "<fake hash>  {output}"`.

**27. Unsaved edit again, then a missing quote inside the shell command**
- *What:* the first forced run printed `Model.csv: OK` (the `echo` change was
  not on disk). Next, `echo "0000...  {output} | md5sum --check` without the
  closing `"` gave `unexpected EOF while looking for matching '"'`, exit 2.
- *Why the second one is a trap:* the rule *did* fail, but from a **shell
  syntax error**, not from a checksum mismatch. The check never ran.
- *Lesson:* make sure a test fails **for the reason I intended**. Read the
  error: `FAILED` + `checksum did NOT match` = the check worked; `unexpected
  EOF` = broken command. A `--dry-run -p` before the real run shows the exact
  command.

---

## Mistakes and confusions during Task 6

**28. Didn't know what "rules" and their settings meant here**
- *What:* "set CPU, memory and runtime in the rules" made no sense to me.
- *Lesson:* a rule is one `rule <name>:` block; its settings (`input`,
  `output`, `shell`, and now `threads`, `resources`) are lines inside it. Task 6
  moves the resource request from the `sbatch` command into rule settings.

**29. "How would I know these keywords exist?"**
- *What:* `threads`, `mem_mb`, `runtime` are named in the task but not explained.
- *Lesson:* look up any unknown keyword in the docs linked at the bottom of the
  task: the Snakemake "Rules" page lists everything that can go inside a rule.
  Nobody memorises these; knowing where to look is the skill.

**30. Account lookup came back empty**
- *What:* `sacctmgr show associations` printed only headers.
- *Lesson:* ask Slurm what an earlier job actually used:
  `sacct -j <jobid> --format=JobID,Account,Partition`. Here: no account,
  partition `standard`. Check the course slides too (the profile slide had
  only a partition and the two status-check options).

**31. Thought the executor's main advantage was choosing local vs. Slurm per rule**
- *Correction:* that was possible in Task 4 too. The real gain: rules don't
  decide *where* they run at all (same Snakefile, local or Slurm), resources are
  real settings, and Snakemake tracks jobs itself instead of a waiting
  `sbatch --wait` per job.

## Mistakes and confusions during Task 7

**32. Put the `slurm-...` options under `default-resources`**
- *Why wrong:* they configure the executor itself, not what each job requests.
  On the command line they were separate options too.
- *Lesson:* resources (partition, memory, time) go under `default-resources`;
  executor settings go at the top level, like `jobs:`.

**33. Copied `align` from the slide into `set-resources`**
- *Why wrong:* `align` is a rule in the slide's example workflow, not in mine.
- *Lesson:* `set-resources` / `set-threads` need my exact rule names
  (`compare_dependency`, `plot_dependency`). An exception with the same values
  as the defaults changes nothing.

**34. Thought "as much as possible in the YAML" was the goal**
- *Correction:* the profile is for things that depend on *where* the workflow
  runs. What a step *needs* (memory, threads) belongs in the rule, with the
  profile only overriding it for a site. Otherwise the knowledge doesn't
  travel with the workflow.

## Mistakes and confusions during Task 8

**35. Put a wildcard in `rule all`**
- *What:* `rule all: input: "plot_dependency-{cohort}.pdf"`
- *Why wrong:* the value of a wildcard comes from a requested filename, and
  `rule all` *is* the request. A blank there is never filled → error
  ("wildcards in input files cannot be determined from output files").
- *Lesson:* `rule all` lists **concrete** filenames (by hand or via `expand()`);
  blanks belong only in the recipe rules.

**36. Put whole filenames in the `expand()` list**
- *What:* `FILES = ["compare_dependency-BRCA.tsv", ...]` with
  `expand("{f}.csv", f=FILES)` → `compare_dependency-BRCA.tsv.csv`, ...
- *Lesson:* the list holds only the part that **changes** (`["BRCA", "LUSC"]`);
  the pattern holds what stays the same.

**37. Wrote "add threads to the shell command"**
- *Lesson:* `threads: 2` is a rule setting on its own line (next to `input:`,
  `output:`, `shell:`); the command refers to it with `{threads}`.

**38. Forgot `jobs: 2` in the profile**
- *Lesson:* `jobs` limits simultaneous Slurm jobs. With `jobs: 1`, BRCA and
  LUSC would have run one after the other.

**39. Took a dry run's `--workers 1` as a real problem** *(the tutor's mistake
as much as mine)*
- *What happened:* dry runs scale threads down to 1 unless `--cores` is given.
- *Lesson:* verify with the real thing: `--cores 2` in the dry run, then
  `sacct`'s `AllocCPUS` after the real run. A dry run is a preview, not proof.

---

## Template for new entries

**N. Short title**
- *What:*
- *Why it failed:*
- *Lesson:*
