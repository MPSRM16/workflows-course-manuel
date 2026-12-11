#!/usr/bin/env Rscript
library(ggplot2)

args <- docopt::docopt("
    Usage: plot_dependency.r [--cohort=<code>]

    Options:
    --cohort=<code>  Comparison cohort [default: BRCA].
")

rows <- read.delim(paste0("compare_dependency-", args$cohort, ".tsv"))
rows$gene <- factor(rows$gene, levels = rev(rows$gene))

plot <- ggplot(rows, aes(median, gene)) +
    geom_vline(xintercept = 0, linetype = "dashed", colour = "grey65") +
    geom_pointrange(aes(xmin = lower, xmax = upper), colour = "#2b6481") +
    expand_limits(x = 0) +
    labs(x = paste(args$cohort, "minus LUAD gene effect (95% credible interval)"),
         y = NULL, title = paste(args$cohort, "vs LUAD")) +
    theme_classic()

ggsave(paste0("plot_dependency-", args$cohort, ".pdf"), plot, width = 7, height = 4)
