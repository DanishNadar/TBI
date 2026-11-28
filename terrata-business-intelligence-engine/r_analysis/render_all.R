reports <- sort(list.files("r_analysis", pattern = "\.Rmd$", full.names = TRUE))
for (report in reports) rmarkdown::render(report, quiet = TRUE, envir = new.env())
