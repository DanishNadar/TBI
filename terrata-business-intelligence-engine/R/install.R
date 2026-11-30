# Installs the R packages the model scripts, tests, and R Markdown reports use. Run once: Rscript R/install.R

packages <- c("jsonlite", "yaml", "Matrix", "glmnet", "rpart", "randomForest", "gbm", "e1071", "mclust", "cluster", "survival", "mgcv", "irlba",
              "testthat", "rmarkdown", "knitr", "readr", "dplyr", "tidyr", "ggplot2", "scales")
missing <- setdiff(packages, rownames(installed.packages()))
if (length(missing)) install.packages(missing, repos = "https://cloud.r-project.org")
cat("R packages ready:", length(packages), "\n")
