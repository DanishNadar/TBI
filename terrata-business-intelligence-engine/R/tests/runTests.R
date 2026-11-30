# Unit tests for the R model code. Run from the engine folder: Rscript R/tests/runTests.R

suppressPackageStartupMessages(library(testthat))
source("R/repeatPurchase.R")
source("R/recommendations.R")
source("R/generalization.R")
modelDir <- normalizePath("outputs/models", mustWork = FALSE)
inputDirectory <- normalizePath(inputDir, mustWork = FALSE)
test_dir("R/tests", env = environment(), stop_on_failure = TRUE, reporter = "check")
