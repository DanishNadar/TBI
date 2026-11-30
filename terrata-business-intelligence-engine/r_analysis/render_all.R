# Knits every R Markdown report, from the engine folder: Rscript r_analysis/render_all.R
reports <- sort(list.files("r_analysis", pattern = "\\.Rmd$", full.names = TRUE))
for (report in reports) rmarkdown::render(report, quiet = TRUE, envir = new.env())
