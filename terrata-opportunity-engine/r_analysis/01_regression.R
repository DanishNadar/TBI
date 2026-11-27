# Multiple linear regression (ISLR Ch. 3): gravity-style model of 2011 export revenue by country. One row per export country, matching opportunityEngine/models/geographic/marketModels.py.
source("r_analysis/00_setup.R")

countries <- read_csv(file.path(TABLE_DIR, "geo_country_cross_section.csv"), show_col_types = FALSE)
model <- lm(logRevenue2011 ~ logGdpPerCapita + logPopulation + logDistanceKm + internetUsersPct, data = countries)
withTrade <- lm(logRevenue2011 ~ logGdpPerCapita + logPopulation + logDistanceKm + internetUsersPct + logUkImportsMappedPc, data = countries)
print(summary(model))
print(anova(model, withTrade))  # nested F-test: does trade add explanatory power?

# Variance inflation factors computed directly (avoids an extra package)
predictors <- c("logGdpPerCapita", "logPopulation", "logDistanceKm", "internetUsersPct")
vif <- sapply(predictors, function(name) {
  others <- setdiff(predictors, name)
  1 / (1 - summary(lm(reformulate(others, name), data = countries))$r.squared)
})

# Leave-one-out cross-validation error (ISLR Ch. 5) using the hat-matrix shortcut
looMse <- mean((residuals(model) / (1 - hatvalues(model)))^2)

# Compare with Python coefficients
python <- read_csv(file.path(TABLE_DIR, "geo_gravity_ols.csv"), show_col_types = FALSE)
rCoefficients <- coef(summary(model))
comparison <- data.frame(term = rownames(rCoefficients), rEstimate = rCoefficients[, 1], rStdError = rCoefficients[, 2], rPValue = rCoefficients[, 4])
comparison$pythonEstimate <- python$estimate[match(sub("\\(Intercept\\)", "(Intercept)", comparison$term), python$term)]
comparison$absoluteDifference <- abs(comparison$rEstimate - comparison$pythonEstimate)
print(comparison)

pdf(NULL)
diagnostics <- data.frame(fitted = fitted(model), residual = residuals(model), iso3 = countries$iso3[as.integer(names(fitted(model)))])
plot <- ggplot(diagnostics, aes(fitted, residual, label = iso3)) + geom_hline(yintercept = 0, colour = "#898781", linetype = "dashed") +
  geom_point(colour = PALETTE[1], size = 2.5) + geom_text(nudge_y = 0.25, size = 3, colour = "#52514e") +
  labs(title = "R: residuals vs fitted, country gravity regression", x = "Fitted log revenue 2011", y = "Residual") + themeEngine
ggsave(file.path(FIGURE_DIR, "r_regression_residuals.png"), plot, width = 7, height = 4.5, dpi = 150)

saveResult(list(
  n = nobs(model), rSquared = summary(model)$r.squared, adjRSquared = summary(model)$adj.r.squared,
  coefficients = comparison, vif = as.list(vif), looCvMse = looMse,
  nestedFTestTradeP = anova(model, withTrade)$`Pr(>F)`[2],
  shapiroResidualP = shapiro.test(residuals(model))$p.value,
  maxAbsCoefficientDifferenceVsPython = max(comparison$absoluteDifference, na.rm = TRUE)
), "regression")
cat("Max |R - Python| coefficient difference:", max(comparison$absoluteDifference, na.rm = TRUE), "\n")
