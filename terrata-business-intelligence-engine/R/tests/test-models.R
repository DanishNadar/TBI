# Saved models load in a fresh session and the selected repeat-purchase model scores new snapshots.

test_that("every saved model loads", {
  paths <- list.files(modelDir, pattern = "\\.rds$", full.names = TRUE)
  skip_if(length(paths) == 0, "run the pipeline first")
  expect_gte(length(paths), 15)
  for (path in paths) expect_true(length(readRDS(path)) > 0, info = basename(path))
})

test_that("the selected repeat-purchase model returns probabilities", {
  metricsPath <- file.path(dirname(modelDir), "metrics", "repeatPurchase.json")
  skip_if(!file.exists(metricsPath), "run the pipeline first")
  best <- fromJSON(metricsPath)$bestModel
  bundle <- readRDS(file.path(modelDir, paste0("repeatPurchase_", best, ".rds")))
  sample <- head(read.csv(file.path(inputDirectory, "repeatPurchase_test.csv")), 50)
  probabilities <- predictRepeatModel(bundle$model, sample)
  expect_length(probabilities, 50)
  expect_true(all(probabilities >= 0 & probabilities <= 1))
})
