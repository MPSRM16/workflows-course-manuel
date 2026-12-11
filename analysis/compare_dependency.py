#!/usr/bin/env python3
from argparse import ArgumentParser

from dask import compute, delayed
import numpy as np
import pandas as pd
import pymc as pm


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


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--cohort", default="BRCA")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("genes", nargs="*", default=["KRAS", "PIK3CA"])
    args = parser.parse_args()

    models = pd.read_csv("../data/Model.csv", usecols=["ModelID", "OncotreeCode"])
    models = models.loc[models["OncotreeCode"].isin(["LUAD", args.cohort])]

    effect_name = lambda name: "ModelID" if name == "Unnamed: 0" else name.partition(" (")[0]
    wanted = lambda name: effect_name(name) in {"ModelID", *args.genes}
    effects = pd.read_csv("../data/CRISPRGeneEffect.csv", usecols=wanted)

    groups = (
        effects.rename(columns=effect_name)
        .merge(models, on="ModelID")
        .assign(is_cohort=lambda data: (data["OncotreeCode"] == args.cohort).astype(int))
        .melt("is_cohort", args.genes, "gene", "score")
        .dropna()
        .groupby("gene", sort=False)
    )

    tasks = [delayed(fit)(gene, group["is_cohort"], group["score"], args.cohort)
             for gene, group in groups]
    scheduler = "synchronous" if args.workers == 1 else "processes"
    results = compute(*tasks, scheduler=scheduler, num_workers=args.workers, chunksize=1)

    pd.DataFrame(results).to_csv(f"compare_dependency-{args.cohort}.tsv", sep="\t", index=False)
