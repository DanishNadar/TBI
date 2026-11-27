# Logistic regression and shrinkage (ISLR Ch. 4-6): repeat purchase within 60 days. Same snapshots, splits, and transformations as models/repeatPurchase/repeatPurchase.py.
source("r_analysis/00_setup.R")

train <- readInput("repeat_train.csv")
validation <- readInput("repeat_validation.csv")
test <- readInput("repeat_test.csv")
features <- setdiff(names(train), c("customerId", "cutoff", "purchased", "futureRevenue"))
combined <- bind_rows(train, validation)

designTrain <- prepareDesign(combined, features)
designTest <- prepareDesign(test, features, designTrain$reference)

# Plain logistic regression (GLM, binomial family)
glmFrame <- data.frame(designTrain$matrix, purchased = combined$purchased)
logistic <- glm(purchased ~ ., data = glmFrame, family = binomial())
logisticAuc <- aucScore(test$purchased, predict(logistic, newdata = data.frame(designTest$matrix), type = "response"))

# Ridge and lasso with 10-fold cross-validation over lambda. Folds are grouped by cutoff month so one month's snapshots never appear in both the fitting and the validation fold.
foldIds <- as.integer(factor(combined$cutoff)) %% 10 + 1
ridge <- cv.glmnet(designTrain$matrix, combined$purchased, family = "binomial", alpha = 0, foldid = foldIds, type.measure = "auc")
lasso <- cv.glmnet(designTrain$matrix, combined$purchased, family = "binomial", alpha = 1, foldid = foldIds, type.measure = "auc")
ridgeAuc <- aucScore(test$purchased, as.numeric(predict(ridge, designTest$matrix, s = "lambda.1se", type = "response")))
lassoAuc <- aucScore(test$purchased, as.numeric(predict(lasso, designTest$matrix, s = "lambda.1se", type = "response")))
lassoCoefficients <- as.matrix(coef(lasso, s = "lambda.1se"))
selected <- rownames(lassoCoefficients)[lassoCoefficients[, 1] != 0 & rownames(lassoCoefficients) != "(Intercept)"]

pdf(NULL)
png(file.path(FIGURE_DIR, "r_lasso_cv.png"), width = 1000, height = 600, res = 140)
plot(lasso, main = "R: lasso logistic, cross-validated AUC by log(lambda)")
dev.off()

pythonMetrics <- fromJSON(file.path("outputs", "metrics", "repeatPurchase.json"))$testMetrics
pythonAuc <- setNames(pythonMetrics$rocAuc, pythonMetrics$model)
result <- list(
  testRows = nrow(test), positiveRate = mean(test$purchased),
  rocAuc = list(logistic = logisticAuc, ridge = ridgeAuc, lasso = lassoAuc),
  pythonRocAuc = list(logistic = unname(pythonAuc["logistic"]), ridge = unname(pythonAuc["ridgeLogistic"]), lasso = unname(pythonAuc["lassoLogistic"])),
  lassoLambda1se = lasso$lambda.1se, lassoSelectedFeatures = selected, ridgeLambda1se = ridge$lambda.1se,
  note = "R tunes lambda by grouped 10-fold CV on train+validation; Python tunes C on the validation window. Small AUC differences are expected."
)
saveResult(result, "logistic_regularization")
print(result[c("rocAuc", "pythonRocAuc")])
