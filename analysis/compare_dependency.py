#!/usr/bin/env python3
import argparse
import pandas as pd
import numpy as np
import pymc as pm
from dask import delayed

# Use this fit unchanged throughout the exercise.
def fit(gene, is_cohort, score, cohort):
    is_cohort, score = np.asarray(is_cohort, dtype=float), np.asarray(score, dtype=float)
    n_cohort = int(is_cohort.sum())

    with pm.Model():
        baseline = pm.Normal("baseline")
        difference = pm.Normal("difference")
        pm.Normal("score", baseline + difference * is_cohort, pm.HalfNormal("sigma"), observed=score)
        draws = pm.sample(500, tune=500, chains=4, cores=1, random_seed=42, progressbar=False)

    lower, median, upper = np.quantile(draws.posterior["difference"].values, [0.025, 0.5, 0.975])
    return dict(gene=gene, cohort=cohort, n_luad=len(score) - n_cohort, n_cohort=n_cohort,
                lower=lower, median=median, upper=upper)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=1) 
    ap.add_argument("cohort", help="OncotreeCode, e.g. BRCA or LUSC")
    ap.add_argument("genes", nargs="+", help="gene symbols, e.g. KRAS PIK3CA")
    args = ap.parse_args()

    # 1. metadata: only two columns, only LUAD + the cohort
    meta = pd.read_csv("../data/Model.csv", usecols=["ModelID", "OncotreeCode"])
    meta = meta[meta.OncotreeCode.isin(["LUAD", args.cohort])]
    meta = meta.assign(is_cohort=(meta.OncotreeCode == args.cohort).astype(int))

    # 2. gene effects: read the header first, then load only what we need
    header = pd.read_csv("../data/CRISPRGeneEffect.csv", nrows=0).columns
    id_col = header[0]                                   # first column holds the ModelID
    wanted = {c: c.partition(" (")[0] for c in header[1:] if c.partition(" (")[0] in args.genes}
    missing = set(args.genes) - set(wanted.values())
    if missing:
        raise SystemExit(f"genes not found: {sorted(missing)}")
    eff = (pd.read_csv("../data/CRISPRGeneEffect.csv", usecols=[id_col, *wanted])
             .rename(columns={id_col: "ModelID", **wanted}))

    # 3. join (eff on the left keeps the starter's row order) and check 1 row per model
    df = eff.merge(meta[["ModelID", "is_cohort"]], on="ModelID",
                   how="inner", validate="one_to_one")

    # 4. wide -> long, drop missing scores
    long = (df.melt(id_vars=["ModelID", "is_cohort"], var_name="gene", value_name="score")
              .dropna(subset=["score"]))

    groups = list(long.groupby("gene", sort=False))

    if args.workers == 1:
        results = []
        for gene, d in groups:
            results.append(fit(gene, d.is_cohort, d.score, args.cohort))
    else:
        tasks = [delayed(fit)(gene, d.is_cohort.to_numpy(), d.score.to_numpy(), args.cohort)
                 for gene, d in groups]
        results = delayed(list)(tasks).compute(scheduler="processes", num_workers=args.workers)

    pd.DataFrame(results).to_csv(f"compare_dependency-{args.cohort}.tsv", sep="\t", index=False)

if __name__ == "__main__":
    main()