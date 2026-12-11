#!/usr/bin/env Rscript
# Use this fit unchanged throughout the exercise.
fit <- function(gene, rows, cohort) {
    model <- rstanarm::stan_glm(score ~ is_cohort, data = rows, chains = 2, cores = 1,
                               iter = 1000, seed = 42, refresh = 0)

    interval <- quantile(as.matrix(model)[, "is_cohort"], c(.025, .5, .975))
    data.frame(gene, cohort, n_luad = sum(rows$is_cohort == 0L), n_cohort = sum(rows$is_cohort),
               lower = interval[1L], median = interval[2L], upper = interval[3L])
}

library(dplyr)

args <- docopt::docopt("
    Usage: compare_dependency.r [--workers=<n>] [--cohort=<code>] [<gene>...]

    Options:
    --workers=<n>     Number of workers [default: 2].
    --cohort=<code>   Comparison cohort [default: BRCA].
")
args$gene <- unlist(args$gene) %||% c("KRAS", "PIK3CA")
workers <- as.integer(args$workers)

models <- readr::read_csv("../data/Model.csv", col_select = c(ModelID, OncotreeCode)) |>
    filter(OncotreeCode %in% c("LUAD", args$cohort))
effects <- readr::read_csv("../data/CRISPRGeneEffect.csv",
    col_select = c(1, starts_with(paste(args$gene, "(")))
)

rows <- effects |>
    rename_with(~ c("ModelID", sub(" \\(.*$", "", .x[-1L]))) |>
    inner_join(models, by = "ModelID") |>
    mutate(is_cohort = as.integer(OncotreeCode == args$cohort)) |>
    tidyr::pivot_longer(all_of(args$gene), names_to = "gene", values_to = "score", values_drop_na = TRUE)

groups <- split(rows, factor(rows$gene, levels = args$gene))
results <- clustermq::Q(fit,
    gene = names(groups), rows = unname(groups),
    const = list(cohort = args$cohort), n_jobs = workers
)

readr::write_tsv(bind_rows(results), paste0("compare_dependency-", args$cohort, ".tsv"))
