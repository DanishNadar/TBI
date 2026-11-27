# Survival analysis (ISLR Ch. 11): time from first observed order to second order, right-censored at the study end. Same table as models/customerValue/survival.py.
source("r_analysis/00_setup.R")

survivalTable <- readInput("survival.csv")
survivalTable$valueTercile <- factor(survivalTable$valueTercile, levels = c("Low first order", "Mid first order", "High first order"))

km <- survfit(Surv(durationDays, event) ~ valueTercile, data = survivalTable)
overall <- survfit(Surv(durationDays, event) ~ 1, data = survivalTable)
logRank <- survdiff(Surv(durationDays, event) ~ valueTercile, data = survivalTable)
logRankP <- 1 - pchisq(logRank$chisq, length(logRank$n) - 1)

covariates <- c("logFirstOrderValue", "logFirstOrderItems", "isUk", "acquiredInAutumn", "firstOrderSeasonalShare", "firstOrderAvgUnitPrice")
train <- survivalTable[as.Date(survivalTable$firstOrderDay) < as.Date("2011-01-01"), ]
holdout <- survivalTable[as.Date(survivalTable$firstOrderDay) >= as.Date("2011-01-01"), ]
centers <- sapply(train[, covariates], mean); scales <- sapply(train[, covariates], sd)
standardize <- function(frame) { frame[, covariates] <- sweep(sweep(frame[, covariates], 2, centers), 2, scales, "/"); frame }
cox <- coxph(reformulate(covariates, "Surv(durationDays, event)"), data = standardize(train))
zph <- cox.zph(cox)  # Schoenfeld residual test of proportional hazards
holdoutConcordance <- concordance(cox, newdata = standardize(holdout))$concordance

pdf(NULL)
png(file.path(FIGURE_DIR, "r_kaplan_meier.png"), width = 1000, height = 650, res = 140)
plot(km, col = PALETTE[1:3], lwd = 2, xlim = c(0, 600), xlab = "Days since first order", ylab = "Share without a second order",
     main = sprintf("R: Kaplan-Meier by first-order value (log-rank p = %.2g)", logRankP))
legend("topright", legend = levels(survivalTable$valueTercile), col = PALETTE[1:3], lwd = 2, bty = "n")
dev.off()

python <- fromJSON(file.path("outputs", "metrics", "survival.json"))
summaryCox <- summary(cox)$coefficients
result <- list(
  customers = nrow(survivalTable), events = sum(survivalTable$event), medianDays = unname(summary(overall)$table["median"]),
  pythonMedianDays = python$kaplanMeier$overallMedianDays, logRankChisq = logRank$chisq, logRankP = logRankP,
  hazardRatios = setNames(as.list(summaryCox[, "exp(coef)"]), rownames(summaryCox)),
  pythonHazardRatios = setNames(as.list(python$cox$coefficients$hazardRatio), python$cox$coefficients$covariate),
  proportionalHazardsP = setNames(as.list(zph$table[, "p"]), rownames(zph$table)), holdoutConcordance = holdoutConcordance,
  note = "R's coxph is unpenalized while Python's lifelines model uses a 0.01 ridge penalty, so hazard ratios differ slightly."
)
saveResult(result, "survival")
print(result[c("medianDays", "pythonMedianDays", "logRankP", "hazardRatios", "pythonHazardRatios", "holdoutConcordance")])
