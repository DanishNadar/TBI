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
| A | repeatPurchase | gradientBoosting | 3 | 0.7963 | 0.6791 | — | — | — | — | — |
| A | customerValue | ridge | 3 | — | — | £710.3 | — | — | — | — |
| A | customerValue | gradientBoosting | 3 | — | — | £433.6 | — | — | — | — |
| B | repeatPurchase | ridgeLogistic | 30 | 0.7982 | 0.6948 | — | +0.0293 | +0.0237 | +0.0358 | 0.000 |
| B | repeatPurchase | gradientBoosting | 30 | 0.8097 | 0.7043 | — | +0.0251 | +0.0207 | +0.0299 | 0.000 |
| B | customerValue | ridge | 30 | — | — | £1,142.7 | +432.4743 | +280.0996 | +551.2486 | 0.000 |
| B | customerValue | gradientBoosting | 30 | — | — | £378.0 | -55.5877 | -95.9067 | -8.6396 | 0.013 |
| C | repeatPurchase | ridgeLogistic | 36 | 0.7973 | 0.6939 | — | -0.0009 | -0.0015 | -0.0004 | 0.000 |
| C | repeatPurchase | gradientBoosting | 36 | 0.8070 | 0.7031 | — | -0.0011 | -0.0040 | +0.0014 | 0.527 |
| C | customerValue | ridge | 36 | — | — | £1,850.6 | +707.8757 | +591.1667 | +826.4140 | 0.000 |
| C | customerValue | gradientBoosting | 36 | — | — | £417.0 | +38.9760 | +30.7326 | +46.8614 | 0.000 |
| D | repeatPurchase | ridgeLogistic | 40 | 0.7969 | 0.6931 | — | -0.0007 | -0.0022 | +0.0004 | 0.320 |
| D | repeatPurchase | gradientBoosting | 40 | 0.8068 | 0.7026 | — | -0.0005 | -0.0012 | +0.0002 | 0.140 |
| D | customerValue | ridge | 40 | — | — | £1,734.3 | -116.2939 | -136.1502 | -96.9893 | 0.000 |
| D | customerValue | gradientBoosting | 40 | — | — | £410.4 | -6.5730 | -10.6268 | -3.1747 | 0.000 |

![Experiments A-D: what each information block adds](../outputs/figures/exp_feature_ablation.png)

*Figure: Experiments A-D: what each information block adds.* Behavioural features change repeat-purchase PR-AUC by +0.027 on average over RFM; World Bank context adds -0.001 and Comtrade -0.001. Every comparison uses the same customers, cutoffs, and model families, with customer-clustered bootstrap intervals in the experiment table. **Business relevance:** Customer behaviour carries the predictive signal; national context mostly duplicates what a customer's own history already reveals.


## Market-level experiment
| label | maeLog | diffVsTransactionOnly | diffCiLow | diffCiHigh | wilcoxonPVsTransactionOnly |
|---|---|---|---|---|---|
| + UN Comtrade · Random forest | 1.120 | -0.033 | -0.076 | +0.005 | 0.104 |
| Transactions only · Random forest | 1.153 | +0.000 | +0.000 | +0.000 | — |
| + World Bank · Random forest | 1.172 | +0.019 | -0.027 | +0.077 | 0.696 |
| Combined · Random forest | 1.175 | +0.022 | -0.022 | +0.069 | 0.384 |
| Transactions only · GAM (splines) | 1.191 | +0.000 | +0.000 | +0.000 | — |
| + World Bank · GAM (splines) | 1.209 | +0.017 | -0.044 | +0.083 | 0.636 |
| Combined · GAM (splines) | 1.247 | +0.059 | -0.064 | +0.173 | 0.696 |
| + UN Comtrade · GAM (splines) | 1.257 | +0.067 | +0.015 | +0.124 | 0.030 |
| + World Bank · Ridge | 1.262 | -0.121 | -0.405 | +0.085 | 0.788 |
| Combined · Lasso | 1.268 | -0.129 | -0.392 | +0.079 | 0.367 |
| + World Bank · Lasso | 1.272 | -0.125 | -0.393 | +0.079 | 0.336 |
| Combined · Ridge | 1.279 | -0.103 | -0.354 | +0.104 | 0.907 |
| + UN Comtrade · Lasso | 1.297 | -0.105 | -0.397 | +0.103 | 0.988 |
| + UN Comtrade · Ridge | 1.307 | -0.075 | -0.354 | +0.123 | 0.615 |
| Transactions only · Ridge | 1.380 | +0.000 | +0.000 | +0.000 | — |
| Transactions only · Lasso | 1.399 | +0.000 | +0.000 | +0.000 | — |
| Transactions only · Multiple regression | 1.404 | +0.000 | +0.000 | +0.000 | — |
| Historical baseline (seasonal naive) | 1.441 | — | — | — | — |
| + World Bank · Multiple regression | 1.487 | +0.083 | -0.043 | +0.210 | 0.287 |
| + UN Comtrade · Multiple regression | 1.488 | +0.086 | -0.018 | +0.206 | 0.442 |
| Combined · Multiple regression | 1.529 | +0.127 | -0.047 | +0.292 | 0.179 |


## Conclusion
- **Behavioural features (B vs A):** repeat purchase (PR-AUC): ridgeLogistic improved (+0.02931), gradientBoosting improved (+0.02512); customer value (MAE): ridge worsened (+432.5), gradientBoosting improved (-55.59).
- **World Bank context (C vs B):** repeat purchase (PR-AUC): ridgeLogistic worsened (-0.0009296), gradientBoosting no significant change (-0.001104); customer value (MAE): ridge worsened (+707.9), gradientBoosting worsened (+38.98).
- **Comtrade trade features (D vs C):** repeat purchase (PR-AUC): ridgeLogistic no significant change (-0.0007341), gradientBoosting no significant change (-0.0005444); customer value (MAE): ridge improved (-116.3), gradientBoosting improved (-6.573).

Net effect of all external context (D vs B): repeatPurchase ridgeLogistic: prAuc 0.6948 -> 0.6931 (worse); repeatPurchase gradientBoosting: prAuc 0.7043 -> 0.7026 (worse); customerValue ridge: mae 1,143 -> 1,734 (worse); customerValue gradientBoosting: mae 378 -> 410.4 (worse).

At market level, 0 of 15 external configurations reduce error with a bootstrap interval below zero, and 1 increase it (+ UN Comtrade · GAM (splines)); the rest are indistinguishable from transactions-only models. The likely reasons: most customers are in the UK (no variation in context), national indicators barely change over two years, and a customer's own history already reveals what its market's context implies. The engine therefore uses behaviour-only customer models (Experiment B feature set) and shows external indicators as labelled context.

## Limitations
Small number of export countries; indicators are annual and national; HS-chapter mapping is approximate; Comtrade preview data are the published (possibly revised) series, not the vintages available in 2010-2011.
