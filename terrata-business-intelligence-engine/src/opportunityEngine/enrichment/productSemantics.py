# Product semantics: product families from what a product is called (TF-IDF) and what it is bought with (basket SVD), a test of whether shared meaning predicts co-purchase, cold-start partner discovery from names alone, family-by-market preference lifts, family momentum, and the wholesale quantity-discount ladder.

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.cluster import KMeans
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.manifold import TSNE
from sklearn.preprocessing import normalize

from opportunityEngine.config import randomSeed, saveJson, saveTable
from opportunityEngine.enrichment.common import HOME_MARKETS, percentileInterval, rng, sales
from opportunityEngine.visualization.style import CATEGORICAL, newFigure, saveFigure

FAMILIES = 14
# Names weigh three times the basket signal, so families stay semantic rather than collapsing into sales eras
TEXT_WEIGHT = 3.0
TEXT_DIMENSIONS = 48
K = 10
MAP_PRODUCTS = 1200
MIN_PRODUCT_CUSTOMERS = 5
# Colours, sizes, and pack words describe variants, not what a product is
VARIANT_WORDS = {"red", "pink", "blue", "white", "black", "green", "ivory", "cream", "purple", "yellow", "orange", "gold", "silver", "grey", "brown",
                 "small", "large", "mini", "jumbo", "big", "medium", "set", "sets", "pack", "assorted", "colour", "colours", "design", "piece", "pc",
                 "pcs", "of", "with", "and", "in", "the", "s", "l", "m"}
DISCOUNT_BANDS = [0, 5, 11, 23, 47, 95, 199, 499, np.inf]
DISCOUNT_LABELS = ["1-5", "6-11", "12-23", "24-47", "48-95", "96-199", "200-499", "500+"]


def productTable() -> pd.DataFrame:
    frame = sales()
    products = frame.groupby("stockCode").agg(description=("description", "first"), revenue=("revenue", "sum"), units=("quantity", "sum"),
                                              customers=("customerId", "nunique"), category=("category", "first"),
                                              firstSale=("invoiceDate", "min")).reset_index()
    return products.loc[products["customers"] >= MIN_PRODUCT_CUSTOMERS].reset_index(drop=True)


def textVectors(products: pd.DataFrame) -> tuple[sparse.csr_matrix, np.ndarray, np.ndarray]:
    vectorizer = TfidfVectorizer(stop_words=list(ENGLISH_STOP_WORDS | VARIANT_WORDS), ngram_range=(1, 2), min_df=3,
                                 token_pattern=r"(?u)\b[a-z][a-z]+\b", sublinear_tf=True)
    tfidf = vectorizer.fit_transform(products["description"].str.lower())
    dense = normalize(TruncatedSVD(n_components=TEXT_DIMENSIONS, random_state=randomSeed()).fit_transform(tfidf))
    return tfidf, dense, np.array(vectorizer.get_feature_names_out())


def basketMatrix(products: pd.DataFrame) -> sparse.csr_matrix:
    # Product x invoice incidence matrix.
    frame = sales()
    lines = frame.loc[frame["stockCode"].isin(products["stockCode"]), ["invoice", "stockCode"]].drop_duplicates()
    invoiceIndex = pd.Index(lines["invoice"].unique())
    productIndex = pd.Index(products["stockCode"])
    return sparse.csr_matrix((np.ones(len(lines)), (productIndex.get_indexer(lines["stockCode"]), invoiceIndex.get_indexer(lines["invoice"]))),
                             shape=(len(productIndex), len(invoiceIndex)))


def basketEmbedding(matrix: sparse.csr_matrix, dimensions: int = 48) -> np.ndarray:
    # Product vectors from who-buys-it-with-what, as in the recommender's SVD.
    return normalize(TruncatedSVD(n_components=dimensions, random_state=randomSeed()).fit_transform(normalize(matrix, norm="l2")))


def learnFamilies(products: pd.DataFrame, tfidf: sparse.csr_matrix, text: np.ndarray, behaviour: np.ndarray, vocabulary: np.ndarray) -> tuple[np.ndarray, list[dict]]:
    # K-Means on name semantics + basket behaviour; each family is labelled by the words most over-represented in it.
    labels = KMeans(n_clusters=FAMILIES, n_init=20, random_state=randomSeed()).fit_predict(np.hstack([text * TEXT_WEIGHT, behaviour]))
    overall = np.asarray(tfidf.mean(axis=0)).ravel()
    families = []
    for index in range(FAMILIES):
        members = labels == index
        distinct = np.asarray(tfidf[members].mean(axis=0)).ravel() - overall
        terms = [term for term in vocabulary[np.argsort(distinct)[::-1]] if " " not in term][:3]
        families.append({"theme": index, "terms": terms, "label": " · ".join(terms), "products": int(members.sum()),
                         "examples": products.loc[members].nlargest(3, "revenue")["description"].tolist()})
    return labels, families


def coPurchase(matrix: sparse.csr_matrix) -> tuple[np.ndarray, np.ndarray]:
    together = (matrix @ matrix.T).toarray()
    counts = np.asarray(matrix.sum(axis=1)).ravel()
    lift = together * matrix.shape[1] / np.outer(counts, counts).clip(min=1)
    return together, lift


def semanticCoherence(text: np.ndarray, together: np.ndarray, lift: np.ndarray) -> dict:
    # Name similarity of strongly co-purchased pairs against random pairs: does meaning predict behaviour?
    rows, cols = np.where(np.triu((together >= 30) & (lift >= 5), k=1))
    generator = rng()
    strong = (text[rows] * text[cols]).sum(axis=1)
    randomRows, randomCols = generator.integers(0, len(text), len(rows)), generator.integers(0, len(text), len(rows))
    random_ = (text[randomRows] * text[randomCols]).sum(axis=1)
    draws = [strong[generator.integers(0, len(strong), len(strong))].mean() - random_[generator.integers(0, len(random_), len(random_))].mean() for _ in range(500)]
    low, high = percentileInterval(np.array(draws))
    threshold = float(np.quantile(random_, 0.95))
    return {"strongPairs": int(len(rows)), "meanSimilarityStrong": float(strong.mean()), "meanSimilarityRandom": float(random_.mean()),
            "differenceCiLow": low, "differenceCiHigh": high, "shareStrongAboveRandomP95": float((strong > threshold).mean())}


def coldStart(products: pd.DataFrame, text: np.ndarray, together: np.ndarray, lift: np.ndarray) -> dict:
    # Products launched after March 2011: can their eventual basket partners be found from the product name alone, before any sale?
    counts = np.diag(together)
    established = np.where((products["firstSale"] < "2011-01-01").to_numpy())[0]
    launched = np.where(((products["firstSale"] >= "2011-03-01").to_numpy()) & (counts >= 30))[0]
    popularity = established[np.argsort(counts[established])[::-1][:K]]
    generator = rng()
    hits = {"names": [], "popularity": [], "random": []}
    for item in launched:
        partners = established[together[item, established] >= 5]
        if len(partners) < K:
            continue
        actual = set(partners[np.argsort(lift[item, partners])[::-1][:K]])
        byName = established[np.argsort(text[established] @ text[item])[::-1][:K]]
        hits["names"].append(len(actual & set(byName)) / K)
        hits["popularity"].append(len(actual & set(popularity)) / K)
        hits["random"].append(len(actual & set(generator.choice(established, K, replace=False))) / K)
    out = {"newProducts": len(hits["names"]), "k": K}
    for key, values in hits.items():
        values = np.array(values)
        low, high = percentileInterval(np.array([values[generator.integers(0, len(values), len(values))].mean() for _ in range(1000)]))
        out[key] = {"precisionAtK": float(values.mean()), "ciLow": low, "ciHigh": high, "anyHit": float((values > 0).mean())}
    return out


def marketLifts(products: pd.DataFrame, theme: np.ndarray, families: list[dict]) -> tuple[pd.DataFrame, pd.DataFrame]:
    frame = sales()
    themeOf = pd.Series(theme, index=products["stockCode"])
    lines = frame.loc[frame["stockCode"].isin(themeOf.index) & frame["iso3"].notna()].assign(theme=lambda f: f["stockCode"].map(themeOf))
    exports = lines.loc[~lines["iso3"].isin(HOME_MARKETS)]
    leaders = exports.groupby("iso3")["revenue"].sum().nlargest(12).index
    pivot = lines.loc[lines["iso3"].isin([*leaders, "GBR"])].pivot_table(index="iso3", columns="theme", values="revenue", aggfunc="sum", fill_value=0)
    share = pivot.div(pivot.sum(axis=1), axis=0)
    overall = lines.groupby("theme")["revenue"].sum() / lines["revenue"].sum()
    lifts = share.div(overall, axis=1)
    momentum = []
    for info in families:
        part = lines.loc[lines["theme"] == info["theme"]]
        before = part.loc[(part["invoiceDate"] >= "2010-01-01") & (part["invoiceDate"] < "2010-12-01"), "revenue"].sum()
        after = part.loc[(part["invoiceDate"] >= "2011-01-01") & (part["invoiceDate"] < "2011-12-01"), "revenue"].sum()
        momentum.append({"theme": info["theme"], "label": info["label"], "revenue": float(part["revenue"].sum()), "share": float(overall.get(info["theme"], 0)),
                         "growth": float(after / before - 1) if before > 0 else None, "products": info["products"]})
    return lifts, pd.DataFrame(momentum)


def discountLadder() -> list[dict]:
    # Unit price paid relative to the product's typical small-order price, by line quantity (sterling list prices, so FX does not blur it).
    frame = sales()
    listPrice = frame.loc[frame["quantity"] <= 11].groupby("stockCode")["priceGbp"].median()
    lines = frame.loc[frame["stockCode"].isin(listPrice.index)].assign(relative=lambda f: f["priceGbp"] / f["stockCode"].map(listPrice))
    lines["band"] = pd.cut(lines["quantity"], DISCOUNT_BANDS, labels=DISCOUNT_LABELS)
    grouped = lines.groupby("band", observed=True).agg(relativePrice=("relative", "median"), revenue=("revenue", "sum"), lines=("relative", "size"))
    grouped["revenueShare"] = grouped["revenue"] / grouped["revenue"].sum()
    return [{"band": band, "relativePrice": float(row.relativePrice), "revenueShare": float(row.revenueShare), "lines": int(row.lines)} for band, row in grouped.iterrows()]


def productMap(products: pd.DataFrame, text: np.ndarray, behaviour: np.ndarray, theme: np.ndarray) -> pd.DataFrame:
    order = np.argsort(products["revenue"].to_numpy())[::-1][:MAP_PRODUCTS]
    layout = TSNE(n_components=2, perplexity=35, init="pca", random_state=randomSeed(), learning_rate="auto").fit_transform(np.hstack([text[order], behaviour[order]]))
    mapped = products.iloc[order][["stockCode", "description", "revenue", "category"]].copy()
    mapped["x"], mapped["y"], mapped["theme"] = layout[:, 0], layout[:, 1], theme[order]
    return mapped


def plotSemantics(mapped: pd.DataFrame, families: list[dict]) -> None:
    figure, axis = newFigure(8, 6.5)
    for info in families:
        part = mapped.loc[mapped["theme"] == info["theme"]]
        axis.scatter(part["x"], part["y"], s=np.clip(np.sqrt(part["revenue"]) / 6, 4, 60), color=CATEGORICAL[info["theme"] % len(CATEGORICAL)], alpha=0.75, label=info["label"])
    axis.set_xticks([]), axis.set_yticks([])
    axis.legend(fontsize=7, ncol=2, loc="lower left")
    axis.set_title("Product map: name semantics + co-purchase behaviour (t-SNE)")
    saveFigure(figure, "sem_product_map", "Enrichment", "Semantic product map",
               "Families learned from product names and baskets; names alone recover a new product's basket partners far better than chance.",
               "Cold-start recommendations, range planning by family, and market-specific family preferences.")


def run() -> dict:
    products = productTable()
    tfidf, text, vocabulary = textVectors(products)
    matrix = basketMatrix(products)
    behaviour = basketEmbedding(matrix)
    theme, families = learnFamilies(products, tfidf, text, behaviour, vocabulary)
    together, lift = coPurchase(matrix)
    coherence = semanticCoherence(text, together, lift)
    cold = coldStart(products, text, together, lift)
    lifts, momentum = marketLifts(products, theme, families)
    mapped = productMap(products, text, behaviour, theme)
    saveTable(mapped, "enrich_product_map")
    saveTable(lifts.reset_index(), "enrich_theme_market_lift")
    saveTable(momentum, "enrich_theme_momentum")
    result = {"products": int(len(products)), "themes": families, "coherence": coherence, "coldStart": cold, "momentum": momentum.to_dict(orient="records"),
              "marketLift": {iso3: {str(k): float(v) for k, v in row.items()} for iso3, row in lifts.iterrows()},
              "discountLadder": discountLadder(),
              "map": [{"code": row.stockCode, "name": row.description, "x": round(float(row.x), 2), "y": round(float(row.y), 2), "theme": int(row.theme),
                       "revenue": round(float(row.revenue), 0)} for row in mapped.itertuples()]}
    saveJson(result, "metrics", "enrichmentSemantics")
    plotSemantics(mapped, families)
    print("Families:", [(info["label"], info["products"]) for info in families])
    print("Coherence:", coherence)
    print("Cold start:", cold)
    return result


if __name__ == "__main__":
    import importlib

    importlib.import_module("opportunityEngine.enrichment.productSemantics").run()
