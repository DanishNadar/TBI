# Hypothesis testing and multiple-testing control (ISLR Ch. 13), replicating opportunityEngine/analysis/statisticalTests.py H1, H2, H3, H5 with base R.
source("r_analysis/00_setup.R")

orders <- readInput("orders.csv") %>% filter(!is.na(iso3))
orders$invoiceDate <- as.POSIXct(orders$invoiceDate, tz = "UTC")

h1 <- wilcox.test(orders$revenue[orders$iso3 != "GBR"], orders$revenue[orders$iso3 == "GBR"])
weekday <- as.integer(format(orders$invoiceDate, "%u"))
keep <- weekday %in% names(which(table(weekday) > 100))
h2 <- kruskal.test(orders$revenue[keep], factor(weekday[keep]))

europe <- c("IRL", "DEU", "FRA", "NLD", "ESP", "CHE", "BEL", "PRT", "CHI", "ITA", "NOR", "SWE", "CYP", "FIN", "AUT", "DNK", "GRC", "POL", "MLT", "ISL", "LTU", "CZE")
customers <- orders %>% group_by(customerId) %>% summarise(orders = n_distinct(invoice), iso3 = last(iso3), .groups = "drop") %>%
  mutate(region = ifelse(iso3 == "GBR", "UK", ifelse(iso3 %in% europe, "Rest of Europe", "Outside Europe")))
h3 <- chisq.test(table(customers$region, customers$orders >= 2))

sameMonths <- orders %>% filter(as.integer(format(invoiceDate, "%m")) <= 11)
year <- format(sameMonths$invoiceDate, "%Y")
h5 <- t.test(log(sameMonths$revenue[year == "2011"]), log(sameMonths$revenue[year == "2010"]), var.equal = FALSE)

pValues <- c(H1 = h1$p.value, H2 = h2$p.value, H3 = h3$p.value, H5 = h5$p.value)
table <- data.frame(id = names(pValues), p = pValues, holm = p.adjust(pValues, "holm"), bh = p.adjust(pValues, "BH"))
python <- read_csv(file.path(TABLE_DIR, "stats_hypothesis_tests.csv"), show_col_types = FALSE)
table$pythonP <- python$pValue[match(table$id, python$id)]
print(table)
saveResult(list(tests = table, note = "Holm/BH are adjusted within the four replicated tests here; Python adjusts across six tests, so adjusted values differ by design."),
           "hypothesis_tests")
