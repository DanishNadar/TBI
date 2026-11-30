# Recommender building blocks: interaction matrices, masking, rules, ranking, and accuracy metrics.

toyLines <- function() {
  data.frame(invoice = c("1", "1", "2", "2", "3", "4"), customerId = c(1, 1, 2, 2, 3, 3), stockCode = c("A", "B", "A", "B", "A", "C"),
             invoiceDate = as.POSIXct(c("2010-01-01", "2010-01-01", "2010-01-02", "2010-01-02", "2010-01-03", "2010-01-04"), tz = "UTC"),
             category = "home_decor", revenue = 1, price = 1, stringsAsFactors = FALSE)
}

test_that("association rules give confidence and lift from invoice baskets", {
  data <- interactionData(toyLines(), as.POSIXct("2011-01-01", tz = "UTC"), minItemCustomers = 1)
  rules <- fitAssociationRules(data, minSupportCount = 1)
  a <- match("A", data$items)
  b <- match("B", data$items)
  expect_equal(rules$confidence[a, b], 2 / 3)
  expect_equal(rules$confidence[b, a], 1)
  expect_equal(rules$lift[a, b], (2 / 3) / (2 / 4))
})

test_that("already-bought items are masked and the top items come out best first", {
  data <- interactionData(toyLines(), as.POSIXct("2011-01-01", tz = "UTC"), minItemCustomers = 1)
  scores <- maskOwned(data, matrix(1, length(data$customers), length(data$items)))
  expect_true(all(is.infinite(scores[match(1, data$customers), match(c("A", "B"), data$items)])))
  expect_true(is.finite(scores[match(1, data$customers), match("C", data$items)]))
  expect_equal(as.vector(topItems(matrix(c(0.1, 0.9, 0.5), nrow = 1), 2)), c(2, 3))
})

test_that("popularity only counts buyers in the 90 days before the cutoff", {
  lines <- toyLines()
  lines$invoiceDate <- as.POSIXct(c("2010-01-01", "2010-01-01", "2010-05-20", "2010-05-20", "2010-05-25", "2010-05-26"), tz = "UTC")
  data <- interactionData(lines, as.POSIXct("2010-06-01", tz = "UTC"), minItemCustomers = 1)
  popularity <- fitPopularity(data)
  expect_equal(popularity$itemScores[match(c("A", "B", "C"), data$items)], c(2, 1, 1) / 3)
})

test_that("recommendation metrics average over customers with new purchases", {
  result <- recommendationMetrics(list("1" = c("a", "b"), "2" = c("c", "d")), list("1" = "a", "2" = "x"), k = 2, catalogSize = 4)
  expect_equal(result$hitRateAt2, 0.5)
  expect_equal(result$precisionAt2, 0.25)
  expect_equal(result$recallAt2, 0.5)
  expect_equal(result$catalogCoverage, 1)
})
