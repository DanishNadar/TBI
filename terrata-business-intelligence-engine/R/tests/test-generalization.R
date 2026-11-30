# Held-out countries never inform their own prediction, and the transfer helpers behave as documented.

test_that("the naive leave-one-out prediction is the mean of the other countries", {
  data <- data.frame(y = c(1, 2, 6))
  expect_equal(leaveOneOut(data, "y", character(0), "naive mean"), c(4, 3.5, 1.5))
})

test_that("leave-one-out OLS matches a fit that never saw the held-out row", {
  data <- data.frame(x = c(1, 2, 3, 4, 5), y = c(2, 4.1, 5.9, 8.2, 9.9))
  predictions <- leaveOneOut(data, "y", "x", "OLS")
  for (position in seq_len(nrow(data))) {
    manual <- predict(lm(y ~ x, data = data[-position, ]), data[position, ])
    expect_equal(predictions[position], unname(manual))
  }
})

test_that("ridge with no penalty is ordinary least squares", {
  data <- data.frame(x1 = c(1, 2, 3, 4, 5, 6), x2 = c(2, 1, 4, 3, 6, 5), y = c(3, 4, 8, 8, 12, 12))
  ridge <- fitRidge(data, c("x1", "x2"), "y", alpha = 0)
  expect_equal(predictRegressor(ridge, data), unname(fitted(lm(y ~ x1 + x2, data = data))), tolerance = 1e-8)
})

test_that("the paired MAE difference is negative when the first model is better", {
  actual <- c(1, 2, 3, 4)
  difference <- pairedMaeDifference(actual, actual + 0.1, actual + 1, draws = 200)
  expect_equal(difference[1], -0.9)
  expect_lt(difference[3], 0)
})

test_that("percentile features are computed within each cutoff", {
  frame <- as.data.frame(setNames(rep(list(c(1, 2, 3, 4)), length(portableFeatures)), portableFeatures))
  frame$cutoff <- c("c1", "c1", "c2", "c2")
  expect_equal(percentileFeatures(frame)$frequency, c(0.5, 1, 0.5, 1))
})

test_that("stratified folds keep the positive rate in every fold", {
  labels <- c(rep(1, 10), rep(0, 40))
  for (assignment in stratifiedFolds(labels, 5, 2)) {
    expect_equal(as.vector(tapply(labels, assignment, sum)), rep(2, 5))
  }
})
