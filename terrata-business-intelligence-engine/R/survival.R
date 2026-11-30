# Time from a customer's first observed order to their second: Kaplan-Meier curves, log-rank tests, and a Cox model checked on later acquisitions.

source("R/common.R")
suppressPackageStartupMessages(library(survival))

coxCovariates <- c("logFirstOrderValue", "logFirstOrderItems", "isUk", "acquiredInAutumn", "firstOrderSeasonalShare", "firstOrderAvgUnitPrice")
groupings <- c("valueTercile", "isUk", "acquiredInAutumn")

# Step-function points of a Kaplan-Meier fit with its 95% band, starting at day 0
kmCurve <- function(fit) {
  list(time = c(0, fit$time), survival = c(1, fit$surv), lower = c(1, fit$lower), upper = c(1, fit$upper), n = fit$n)
}

logRank <- function(table, column) {
  test <- survdiff(Surv(durationDays, event) ~ table[[column]], data = table)
  degrees <- length(test$n) - 1
  list(testStatistic = test$chisq, pValue = pchisq(test$chisq, degrees, lower.tail = FALSE), degreesOfFreedom = degrees)
}

kaplanMeier <- function(table) {
  results <- list()
  curves <- list()
  for (column in groupings) {
    levels <- sort(unique(as.character(table[[column]])))
    curves[[column]] <- lapply(setNames(levels, levels), function(level) {
      kmCurve(survfit(Surv(durationDays, event) ~ 1, data = table[as.character(table[[column]]) == level, ]))
    })
    results[[column]] <- logRank(table, column)
  }
  overall <- survfit(Surv(durationDays, event) ~ 1, data = table)
  survivalAt <- function(day) summary(overall, times = day)$surv
  median <- unname(summary(overall)$table["median"])
  results$overallMedianDays <- if (is.na(median)) NULL else median
  results$secondOrderWithin90Days <- 1 - survivalAt(90)
  results$secondOrderWithin180Days <- 1 - survivalAt(180)
  terciles <- sort(unique(table$valueTercile))
  pairs <- combn(terciles, 2, simplify = FALSE)
  results$valueTercilePairwise <- setNames(lapply(pairs, function(pair) logRank(table[table$valueTercile %in% pair, ], "valueTercile")$pValue),
                                           sapply(pairs, paste, collapse = " vs "))
  list(results = results, curves = curves)
}

# Standardized Cox model fit on earlier acquisitions, concordance checked on later ones
fitCox <- function(table, holdoutFrom) {
  firstDay <- as.Date(substr(table$firstOrderDay, 1, 10))
  train <- table[firstDay < as.Date(holdoutFrom), ]
  holdout <- table[firstDay >= as.Date(holdoutFrom), ]
  centers <- sapply(train[coxCovariates], mean)
  scales <- sapply(train[coxCovariates], sd)
  standardize <- function(frame) {
    frame[coxCovariates] <- sweep(sweep(as.matrix(frame[coxCovariates]), 2, centers, "-"), 2, scales, "/")
    frame
  }
  formula <- as.formula(paste("Surv(durationDays, event) ~", paste(coxCovariates, collapse = " + ")))
  fit <- coxph(formula, data = standardize(train))
  holdoutRisk <- predict(fit, newdata = standardize(holdout), type = "lp")
  holdoutConcordance <- concordance(Surv(holdout$durationDays, holdout$event) ~ holdoutRisk, reverse = TRUE)$concordance
  phTest <- cox.zph(fit, transform = "rank")$table
  estimates <- summary(fit)$coefficients
  intervals <- summary(fit)$conf.int
  coefficients <- data.frame(covariate = rownames(estimates), coef = estimates[, "coef"], hazardRatio = estimates[, "exp(coef)"],
                             hrLow = intervals[, "lower .95"], hrHigh = intervals[, "upper .95"], pValue = estimates[, "Pr(>|z|)"],
                             phTestP = phTest[rownames(estimates), "p"])
  saveModel(list(model = fit, centers = centers, scales = scales, covariates = coxCovariates), "survival_cox")
  list(trainCustomers = nrow(train), holdoutCustomers = nrow(holdout), trainConcordance = unname(fit$concordance["concordance"]),
       holdoutConcordance = holdoutConcordance, coefficients = coefficients, phViolations = I(coefficients$covariate[coefficients$phTestP < 0.05]))
}

main <- function() {
  config <- settings$survival
  table <- readInput("survival_table.csv")
  km <- kaplanMeier(table)
  cox <- fitCox(table, config$holdoutFrom)
  writeTable(cox$coefficients, "surv_cox_summary")
  writeResult(km$curves, "survival", "kaplanMeierCurves")
  write_json(list(event = "second order on a later day", origin = "first observed order day", customers = nrow(table), events = sum(table$event),
                  censored = sum(table$event == 0), kaplanMeier = km$results, cox = cox, firstOrderAfter = config$firstOrderAfter, studyEnd = config$studyEnd),
             "outputs/metrics/survival.json", auto_unbox = TRUE, digits = NA, na = "null", null = "null", pretty = TRUE)
  print(cox$coefficients, row.names = FALSE)
}

if (sys.nframe() == 0) main()
