# Evaluation metrics, bootstrap resampling, OLS, and the RFM baseline.

test_that("ROC-AUC counts correctly ordered positive-negative pairs", {
  expect_equal(rocAuc(c(1, 1, 0, 0), c(0.9, 0.8, 0.2, 0.1)), 1)
  expect_equal(rocAuc(c(1, 0, 1, 0), c(0.9, 0.8, 0.7, 0.1)), 0.75)
  expect_equal(rocAuc(c(1, 0), c(0.5, 0.5)), 0.5)
})

test_that("average precision and precision at k", {
  labels <- c(1, 0, 1, 0)
  scores <- c(0.9, 0.8, 0.7, 0.1)
  expect_equal(averagePrecision(labels, scores), 0.5 * 1 + 0.5 * 2 / 3)
  expect_equal(precisionAtK(labels, scores, 2), 0.5)
})

test_that("classification metrics use the given threshold", {
  metrics <- classificationMetrics(c(1, 0, 1, 0), c(0.9, 0.8, 0.7, 0.1), 0.75, c(2))
  expect_equal(c(metrics$cm_tp, metrics$cm_fp, metrics$cm_fn, metrics$cm_tn), c(1, 1, 1, 1))
  expect_equal(metrics$precision, 0.5)
  expect_true(bestF1Threshold(c(1, 0, 1, 0), c(0.9, 0.8, 0.7, 0.1)) %in% quantile(c(0.9, 0.8, 0.7, 0.1), seq(0.05, 0.95, length.out = 91), names = FALSE))
})

test_that("regression metrics capture revenue in the predicted top decile", {
  actual <- c(rep(0, 9), 100)
  perfect <- regressionMetrics(actual, actual)
  expect_equal(perfect$mae, 0)
  expect_equal(perfect$top10RevenueCapture, 1)
  expect_equal(regressionMetrics(actual, rev(actual))$top10RevenueCapture, 0)
})

test_that("the clustered bootstrap keeps every customer's snapshots together", {
  groups <- c(1, 1, 2, 2, 2, 3)
  for (index in clusteredBootstrapIndices(groups, 20, 1)) {
    drawn <- table(groups[index])
    expect_true(all(drawn %% table(groups)[names(drawn)] == 0))
  }
})

test_that("OLS recovers known coefficients", {
  set.seed(0)
  frame <- data.frame(x1 = rnorm(200), x2 = rnorm(200))
  frame$y <- 1.5 + 2 * frame$x1 - frame$x2 + rnorm(200, sd = 0.1)
  result <- olsSummary(frame, "y", c("x1", "x2"))
  expect_equal(result$coefficients$estimate, c(1.5, 2, -1), tolerance = 0.05)
  expect_gt(result$rSquared, 0.99)
})

test_that("RFM quintiles are balanced and recent customers score high", {
  scores <- quintileScore(1:100, higherIsBetter = FALSE)
  expect_equal(as.vector(table(scores)), rep(20, 5))
  expect_equal(scores[1], 5)
})

test_that("the scaler log-transforms skewed features and standardizes on the training data", {
  frame <- data.frame(frequency = c(0, 1, 3, 7), returnRate = c(0.1, 0.2, 0.3, 0.4))
  scaler <- fitScaler(frame, c("frequency", "returnRate"))
  scaled <- applyScaler(scaler, frame)
  expect_equal(unname(colMeans(scaled)), c(0, 0), tolerance = 1e-12)
  expect_equal(scaler$logColumns, "frequency")
})
