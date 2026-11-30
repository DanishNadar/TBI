# Daily demand nowcast: rolling-origin Poisson boosting per month of 2011, adding holiday, weather, and market feature blocks one at a time.

source("R/common.R")
suppressPackageStartupMessages(library(gbm))

testMonths <- seq(as.Date("2011-01-01"), as.Date("2011-11-01"), by = "month")
bootstraps <- 2000
featureSets <- list(calendar = c("calendar"), holidays = c("calendar", "holidays"), weather = c("calendar", "holidays", "weather"),
                    markets = c("calendar", "holidays", "weather", "markets"))
setLabels <- c(seasonalNaive = "Seasonal naive (same weekday last year)", calendar = "Calendar only", holidays = "+ Holiday calendars",
               weather = "+ Weather", markets = "+ FX & consumer confidence")

fitDaily <- function(train, columns) {
  set.seed(seed)
  data <- train[, columns, drop = FALSE]
  data$dayOfWeek <- factor(data$dayOfWeek, levels = 0:6)
  gbm.fit(data, train$orders, distribution = "poisson", n.trees = 400, interaction.depth = 4, shrinkage = 0.04, n.minobsinnode = 10,
          bag.fraction = 0.8, verbose = FALSE)
}

predictDaily <- function(model, frame, columns) {
  data <- frame[, columns, drop = FALSE]
  data$dayOfWeek <- factor(data$dayOfWeek, levels = 0:6)
  predict(model, data, n.trees = model$n.trees, type = "response")
}

# For each test month, train on every earlier day and predict each day of the month
rollingForecasts <- function(data, blocks) {
  predictions <- data[data$date >= testMonths[1], c("date", "orders")]
  names(predictions)[2] <- "actual"
  lastYear <- match(predictions$date - 364, data$date)
  predictions$seasonalNaive <- data$orders[lastYear]
  for (key in names(featureSets)) {
    columns <- unlist(blocks[featureSets[[key]]], use.names = FALSE)
    values <- rep(NA_real_, nrow(predictions))
    for (index in seq_along(testMonths)) {
      month <- testMonths[index]
      nextMonth <- seq(month, by = "month", length.out = 2)[2]
      model <- fitDaily(data[data$date < month, ], columns)
      rows <- predictions$date >= month & predictions$date < nextMonth
      values[rows] <- predictDaily(model, data[match(predictions$date[rows], data$date), ], columns)
    }
    predictions[[key]] <- values
  }
  predictions[complete.cases(predictions), ]
}

evaluate <- function(predictions, data) {
  keys <- c("seasonalNaive", names(featureSets))
  errors <- lapply(setNames(keys, keys), function(key) abs(predictions[[key]] - predictions$actual))
  set.seed(seed)
  draws <- replicate(bootstraps, sample.int(nrow(predictions), nrow(predictions), replace = TRUE))
  holidayDates <- data$date[data$isHomeHoliday == 1 | data$exportHolidayShare > 0.2]
  holidayDays <- predictions$date %in% holidayDates
  rows <- lapply(keys, function(key) {
    difference <- errors[[key]] - errors$calendar
    means <- apply(draws, 2, function(index) mean(difference[index]))
    list(key = key, label = setLabels[[key]], mae = mean(errors[[key]]), wape = sum(errors[[key]]) / sum(predictions$actual),
         maeHolidayDays = if (any(holidayDays)) mean(errors[[key]][holidayDays]) else NULL, diffVsCalendar = mean(difference),
         diffCiLow = quantile(means, 0.025, names = FALSE), diffCiHigh = quantile(means, 0.975, names = FALSE))
  })
  list(rows = rows, testDays = nrow(predictions), holidayDays = sum(holidayDays), meanDailyOrders = mean(predictions$actual))
}

# Permutation importance of the full model on Sep-Nov 2011, from a model trained before September
importance <- function(data, blocks) {
  columns <- unlist(blocks[featureSets$markets], use.names = FALSE)
  train <- data[data$date < as.Date("2011-09-01"), ]
  test <- data[data$date >= as.Date("2011-09-01") & data$date < as.Date("2011-12-01"), ]
  model <- fitDaily(train, columns)
  negativeMae <- function(actual, predicted) -mean(abs(actual - predicted))
  table <- permutationImportance(function(frame) predictDaily(model, frame, columns), test, test$orders, columns, negativeMae, repeats = 20, seed = seed)
  blockOf <- setNames(rep(names(blocks), sapply(blocks, length)), unlist(blocks, use.names = FALSE))
  lapply(seq_len(nrow(table)), function(row) list(feature = table$feature[row], block = blockOf[[table$feature[row]]], importance = table$importance[row], std = table$std[row]))
}

main <- function() {
  blocks <- readInputJson("nowcast_blocks.json")
  results <- list()
  for (scope in c("uk", "exports")) {
    data <- readInput(paste0("nowcast_", scope, ".csv"))
    data$date <- as.Date(data$date)
    predictions <- rollingForecasts(data, blocks)
    writeTable(transform(predictions, date = format(date, "%Y-%m-%d")), paste0("enrich_nowcast_", scope))
    window <- predictions[predictions$date >= as.Date("2011-03-15") & predictions$date <= as.Date("2011-06-15"), ]
    sample <- lapply(seq_len(nrow(window)), function(row) list(date = format(window$date[row], "%Y-%m-%d"), actual = window$actual[row],
                                                                calendar = window$calendar[row], full = window$markets[row], holidays = window$holidays[row]))
    results[[scope]] <- list(evaluation = evaluate(predictions, data), importance = importance(data, blocks), sample = sample)
    logStep("nowcast", scope)
  }
  results$featureBlocks <- blocks
  results$testWindow <- c(format(testMonths[1], "%Y-%m-%d"), "2011-11-30")
  write_json(results, "outputs/metrics/enrichmentNowcast.json", auto_unbox = TRUE, digits = NA, na = "null", null = "null", pretty = TRUE)
  for (scope in c("uk", "exports")) {
    for (row in results[[scope]]$evaluation$rows) cat(scope, row$key, round(row$mae, 3), round(row$diffCiLow, 3), round(row$diffCiHigh, 3), "\n")
  }
}

if (sys.nframe() == 0) main()
