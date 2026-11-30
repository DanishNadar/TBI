# 9. External data ablation

**Question:** does external geographic-economic context improve predictions over transaction data alone?

## Data
- **World Bank WDI** (CC BY 4.0): gdpPerCapitaUsd, gdpPerCapitaPppUsd, population, householdConsumptionPerCapitaUsd, internetUsersPct, gdpGrowthPct, 2008-2011, for 40 study countries. Coverage per variable: gdpGrowthPct 100%, gdpPerCapitaPppUsd 98%, gdpPerCapitaUsd 100%, householdConsumptionPerCapitaUsd 92%, internetUsersPct 98%, population 100%. Missing: gdpGrowthPct: CHI, gdpPerCapitaPppUsd: CHI, gdpPerCapitaUsd: CHI, householdConsumptionPerCapitaUsd: BMU, CHI, NGA, internetUsersPct: CHI.
- **UN Comtrade** (public preview API): imports by 38 reporters from the UK and from the world, HS chapters TOTAL, 39, 42, 48, 63, 69, 70, 71, 83, 94, 95, 2008-2011 (3,343 tidy rows). Missing reporters: CHI (Channel Islands are not a Comtrade reporter).
- **Publication lag:** a snapshot in calendar year t uses indicator year t - 1. **Imputation:** missing values take the same year's cross-country median, and `tradeMissing` flags absent trade data (including the UK, which cannot import from itself).

## Customer-level experiments (A-D)
Same customers, cutoffs, splits, and model families; only the feature set changes. Δ compares each experiment with the previous one (PR-AUC: higher is better; MAE: lower is better) with customer-clustered bootstrap 95% CIs.

| experiment | task | model | features | rocAuc | prAuc | mae | deltaPrimary | deltaCiLow | deltaCiHigh | pValue |
|---|---|---|---|---|---|---|---|---|---|---|
| A | repeatPurchase | ridgeLogistic | 3 | 0.7888 | 0.6655 | — | — | — | — | — |
| A | repeatPurchase | gradientBoosting | 3 | 0.7955 | 0.6793 | — | — | — | — | — |
| A | customerValue | ridge | 3 | — | — | $600.1 | — | — | — | — |
| A | customerValue | gradientBoosting | 3 | — | — | $422.8 | — | — | — | — |
| B | repeatPurchase | ridgeLogistic | 30 | 0.7984 | 0.6947 | — | +0.0292 | +0.0241 | +0.0347 | 0.000 |
| B | repeatPurchase | gradientBoosting | 30 | 0.7923 | 0.6939 | — | +0.0147 | +0.0098 | +0.0191 | 0.000 |
| B | customerValue | ridge | 30 | — | — | $807.2 | +207.1107 | +87.8305 | +360.5319 | 0.000 |
| B | customerValue | gradientBoosting | 30 | — | — | $381.3 | -41.5638 | -72.4509 | -17.6772 | 0.000 |
| C | repeatPurchase | ridgeLogistic | 36 | 0.7976 | 0.6938 | — | -0.0009 | -0.0015 | -0.0004 | 0.000 |
| C | repeatPurchase | gradientBoosting | 36 | 0.7911 | 0.6929 | — | -0.0011 | -0.0018 | -0.0002 | 0.020 |
| C | customerValue | ridge | 36 | — | — | $760.3 | -46.8989 | -64.5418 | -29.5588 | 0.000 |
| C | customerValue | gradientBoosting | 36 | — | — | $385.5 | +4.1831 | +2.6790 | +5.4754 | 0.000 |
| D | repeatPurchase | ridgeLogistic | 40 | 0.7972 | 0.6929 | — | -0.0008 | -0.0021 | +0.0003 | 0.260 |
| D | repeatPurchase | gradientBoosting | 40 | 0.7913 | 0.6930 | — | +0.0001 | -0.0004 | +0.0007 | 0.760 |
| D | customerValue | ridge | 40 | — | — | $708.6 | -51.7567 | -93.8137 | -6.5245 | 0.040 |
| D | customerValue | gradientBoosting | 40 | — | — | $384.9 | -0.5758 | -0.8066 | -0.3585 | 0.000 |

![Experiments A-D: what each information block adds](../outputs/figures/exp_feature_ablation.png)

*Figure: Experiments A-D: what each information block adds.* Behavioural features change repeat-purchase PR-AUC by +0.022 on average over RFM; World Bank context adds -0.001 and Comtrade -0.000. Every comparison uses the same customers, cutoffs, and model families, with customer-clustered bootstrap intervals in the experiment table. **Business relevance:** Customer behaviour carries the predictive signal; national context mostly duplicates what a customer's own history already reveals.


## Market-level experiment
| label | maeLog | diffVsTransactionOnly | diffCiLow | diffCiHigh | wilcoxonPVsTransactionOnly |
|---|---|---|---|---|---|
| + UN Comtrade · Random forest | 1.103 | -0.048 | -0.119 | +0.009 | 0.600 |
| Transactions only · Random forest | 1.151 | +0.000 | +0.000 | +0.000 | — |
| + World Bank · Random forest | 1.176 | +0.028 | -0.048 | +0.119 | 0.883 |
| Combined · Random forest | 1.177 | +0.028 | -0.053 | +0.114 | 0.572 |
| Combined · Ridge | 1.287 | -0.216 | -0.552 | +0.021 | 0.277 |
| Combined · Lasso | 1.327 | -0.181 | -0.537 | +0.059 | 0.320 |
| + World Bank · Lasso | 1.333 | -0.174 | -0.526 | +0.064 | 0.301 |
| + World Bank · Ridge | 1.334 | -0.169 | -0.548 | +0.079 | 0.980 |
| + UN Comtrade · Ridge | 1.359 | -0.144 | -0.536 | +0.101 | 0.915 |
| + UN Comtrade · Lasso | 1.362 | -0.150 | -0.569 | +0.099 | 0.996 |
| Transactions only · GAM (splines) | 1.491 | +0.000 | +0.000 | +0.000 | — |
| Transactions only · Ridge | 1.493 | +0.000 | +0.000 | +0.000 | — |
| Transactions only · Lasso | 1.500 | +0.000 | +0.000 | +0.000 | — |
| Historical baseline (seasonal naive) | 1.508 | — | — | — | — |
| Transactions only · Multiple regression | 1.523 | +0.000 | +0.000 | +0.000 | — |
| + World Bank · GAM (splines) | 1.568 | +0.080 | -0.039 | +0.225 | 0.260 |
| + UN Comtrade · GAM (splines) | 1.569 | +0.080 | -0.029 | +0.206 | 0.412 |
| Combined · GAM (splines) | 1.582 | +0.093 | -0.078 | +0.252 | 0.234 |
| + World Bank · Multiple regression | 1.613 | +0.093 | -0.034 | +0.258 | 0.277 |
| + UN Comtrade · Multiple regression | 1.613 | +0.093 | -0.028 | +0.237 | 0.407 |
| Combined · Multiple regression | 1.659 | +0.140 | -0.044 | +0.331 | 0.137 |


## Conclusion
- **Behavioural features (B vs A):** repeat purchase (PR-AUC): ridgeLogistic improved (+0.02923), gradientBoosting improved (+0.01466); customer value (MAE): ridge worsened (+207.1), gradientBoosting improved (-41.56).
- **World Bank context (C vs B):** repeat purchase (PR-AUC): ridgeLogistic worsened (-0.0009179), gradientBoosting worsened (-0.001054); customer value (MAE): ridge improved (-46.9), gradientBoosting worsened (+4.183).
- **Comtrade trade features (D vs C):** repeat purchase (PR-AUC): ridgeLogistic no significant change (-0.0008468), gradientBoosting no significant change (+0.000112); customer value (MAE): ridge improved (-51.76), gradientBoosting improved (-0.5758).

Net effect of all external context (D vs B): repeatPurchase ridgeLogistic: prAuc 0.6947 -> 0.6929 (worse); repeatPurchase gradientBoosting: prAuc 0.6939 -> 0.693 (worse); customerValue ridge: mae 807.2 -> 708.6 (better); customerValue gradientBoosting: mae 381.3 -> 384.9 (worse).

At market level, 0 of 15 external configurations reduce error with a bootstrap interval below zero, and 0 increase it; the rest are indistinguishable from transactions-only models. The likely reasons: most customers are in the UK (no variation in context), national indicators barely change over two years, and a customer's own history already reveals what its market's context implies. The engine therefore uses behaviour-only customer models (Experiment B feature set) and shows external indicators as labelled context.

## Limitations
Small number of export countries; indicators are annual and national; HS-chapter mapping is approximate; Comtrade preview data are the published (possibly revised) series, not the vintages available in 2010-2011.
