# Run every R replication script in order. From the repository root: Rscript r_analysis/run_all.R. Requires the Python pipeline to have run first (it writes data/features/r/*.csv).
scripts <- c("01_regression.R", "02_logistic_regularization.R", "03_pca_clustering.R", "04_hypothesis_tests.R", "05_survival.R")
for (script in scripts) {
  cat("\n==== ", script, " ====\n", sep = "")
  source(file.path("r_analysis", script), echo = FALSE)
}
cat("\nR results written to outputs/r/\n")
