"""Independent, chronological experiments. All returns are in percent."""

import itertools

import numpy as np
import pandas as pd
from catboost import CatBoostRegressor, Pool
from lightgbm import LGBMRegressor
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.feature_selection import SelectKBest, f_regression
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import log_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import DMatrix, XGBRegressor

MIN_ROWS = 600
BASE = ["Random walk", "Historical mean", "Momentum", "Linear"]
TREES = ["Random Forest", "XGBoost", "LightGBM", "CatBoost"]
CLASSES = ["bearish", "sideways", "bullish"]


class Insufficient(ValueError):
    pass


def models(depth):
    common = {"n_estimators": 48, "max_depth": depth, "random_state": 17, "n_jobs": 1}
    return [
        RandomForestRegressor(**common, min_samples_leaf=8),
        XGBRegressor(**common, learning_rate=0.06),
        LGBMRegressor(**common, learning_rate=0.06, num_leaves=2**depth, verbosity=-1),
        CatBoostRegressor(
            iterations=48,
            depth=depth,
            learning_rate=0.06,
            random_seed=17,
            thread_count=1,
            verbose=False,
            allow_writing_files=False,
        ),
    ]


def split(frame):
    n = len(frame)
    if n < MIN_ROWS:
        raise Insufficient(f"Need {MIN_ROWS} complete labelled sessions. Found {n}.")
    cuts = [int(n * p) for p in (0.40, 0.50, 0.60, 0.70, 0.85)]

    def before(i):
        return np.flatnonzero(frame.end.to_numpy() < frame.index[i])

    # No validation outcome may enter tuning until it is observable.
    folds = [(before(i), before(j)[i:]) for i, j in itertools.pairwise(cuts[:4])]
    return folds, before(cuts[3]), before(cuts[4])[cuts[3] :], np.arange(cuts[4], n)


def prepare(x, y, train):
    x = x.loc[:, x.iloc[train].nunique() > 1]
    if x.empty:
        raise Insufficient("No varying training features")
    transform = make_pipeline(
        SimpleImputer(strategy="median", add_indicator=True),
        StandardScaler(),
        SelectKBest(f_regression, k="all"),
    )
    transform.fit(x.iloc[train], y[train])
    sel = transform[-1]
    sel.k = min(len(sel.scores_), 24)
    return pd.DataFrame(
        transform.transform(x), columns=transform.get_feature_names_out()
    )


def rmse(y, p):
    return float(np.mean((y - p) ** 2) ** 0.5)


def tune(x, y, folds):
    scores = {d: [] for d in (2, 4)}
    for train, val in folds:
        if not len(val):
            raise Insufficient("No mature validation labels")
        z = prepare(x, y, train)
        for depth, values in scores.items():
            values.append(
                [
                    rmse(
                        y[val], model.fit(z.iloc[train], y[train]).predict(z.iloc[val])
                    )
                    for model in models(depth)
                ]
            )
    avg = np.array([np.mean(v, axis=0) for v in scores.values()])
    depths = np.array(list(scores))[avg.argmin(axis=0)]
    weights = 1 / np.maximum(avg.min(axis=0), 1e-6) ** 2
    return depths, weights / weights.sum(), scores


def garch(frame, train, h):
    from arch import arch_model

    fallback = frame.sigma.to_numpy() * np.sqrt(h)
    r = frame.daily.to_numpy()
    # Break the recursion at missing sessions. Fit on a continuous training tail.
    pos = frame.session.to_numpy()
    start = np.flatnonzero(np.diff(pos[train]) != 1)
    series = r[(start[-1] + 1 if len(start) else 0) : train[-1] + 1]
    if len(series) < 250 or np.std(series) < 0.01:
        return fallback, "Trailing 20"
    fit = arch_model(series, mean="Zero", rescale=False).fit(
        disp="off", show_warning=False
    )
    w, a, b = fit.params.to_numpy()
    if fit.convergence_flag or not 0 < a + b < 1:
        return fallback, "Trailing 20"
    variance = fit.conditional_volatility[-1] ** 2
    for i in range(train[-1], len(frame)):
        if i and pos[i] != pos[i - 1] + 1:
            variance = frame.sigma.iloc[i] ** 2
        variance = w + a * r[i] ** 2 + b * variance
        v = variance
        total = 0.0
        for _ in range(h):
            total += v
            v = w + (a + b) * v
        fallback[i] = np.sqrt(total)
    return fallback, "GARCH(1,1)"


def explain(fitted, weights, z):
    import shap

    last = z.iloc[[-1]]
    rf, xgb, lgb, cat = fitted
    contributions = [
        shap.TreeExplainer(rf).shap_values(last)[0],
        xgb.get_booster().predict(DMatrix(last), pred_contribs=True)[0, :-1],
        lgb.booster_.predict(last, pred_contrib=True)[0, :-1],
        cat.get_feature_importance(Pool(last), type="ShapValues", thread_count=1)[
            0, :-1
        ],
    ]
    values = dict(zip(z.columns, (weights @ np.asarray(contributions)).tolist()))
    ordered = sorted(values, key=lambda k: -abs(values[k]))

    def factors(direction):
        return [
            {"name": k, "points": values[k]}
            for k in ordered
            if values[k] * direction > 0
        ][:5]

    return {"supporting": factors(1), "opposing": factors(-1), "shap": values}


def percentages(p):
    parts = np.floor(p * 10000).astype(int)
    parts[np.argsort(parts - p * 10000)[: 10000 - parts.sum()]] += 1
    return dict(zip(CLASSES, (parts / 100).tolist()))


def run(frame, features, h, *, replay_start=None):
    # Last row is a separate, unlabelled inference origin.
    labelled = frame[frame.end.notna()]
    if replay_start is None:
        folds, tr, cal, test = split(labelled)
    else:
        # Outer assessment starts at a fixed boundary. All inner labels must
        # mature before it, including those used for probability calibration.
        history = labelled[labelled.end < replay_start]
        folds, tr, cal, _ = split(history)
        test = np.flatnonzero(labelled.index >= replay_start)
        if not len(test):
            raise Insufficient("No assessment origins")
    data = pd.concat([labelled, frame.tail(1)])
    x = data[features]
    y = data.target.to_numpy()
    band = data.band.to_numpy()
    c = np.sign(y) * (np.abs(y) > band)
    for ids in (tr, cal):
        if min(np.sum(c[ids] == i) for i in (-1, 0, 1)) < 5:
            raise Insufficient(
                "Need five observations per class in fit and calibration"
            )
    depths, w, scores = tune(x, y, folds)
    z = prepare(x, y, tr)
    train = z.iloc[tr]
    fitted = [models(int(d))[i].fit(train, y[tr]) for i, d in enumerate(depths)]
    pred = dict(zip(TREES, [model.predict(z) for model in fitted]))
    ensemble = w @ np.array(list(pred.values()))
    pred.update(
        {
            "Random walk": np.zeros(len(y)),
            "Historical mean": np.full(len(y), y[tr].mean()),
            "Momentum": data.momentum.to_numpy(),
            "Linear": LinearRegression().fit(train, y[tr]).predict(z),
            "Ensemble": ensemble,
        }
    )
    logistic = LogisticRegression(max_iter=1000).fit(train, c[tr]).predict_proba(z)
    inputs = np.column_stack([ensemble / band, np.log(np.maximum(logistic, 1e-8))])
    probs = (
        LogisticRegression(max_iter=1000).fit(inputs[cal], c[cal]).predict_proba(inputs)
    )
    prior = np.tile([(c[tr] == i).mean() for i in (-1, 0, 1)], (len(y), 1))
    sorted_quantiles = np.sort(
        [
            GradientBoostingRegressor(
                loss="quantile", alpha=q, n_estimators=60, max_depth=2, random_state=17
            )
            .fit(train, y[tr])
            .predict(z)
            for q in (0.1, 0.9)
        ],
        axis=0,
    )
    lo, hi = sorted_quantiles
    margin = max(
        0,
        float(
            np.quantile(
                np.maximum(lo[cal] - y[cal], y[cal] - hi[cal]), 0.8, method="higher"
            )
        ),
    )
    lo, hi = lo - margin, hi + margin
    positions = frame.index.get_indexer(data.index)
    full_vol, method = garch(frame, np.arange(positions[tr[-1]] + 1), h)
    vol = full_vol[positions]
    if replay_start is not None:
        return {
            # Same frozen fit as these assessment rows, never a separate tv11 run.
            "origin": {
                "at": data.index[-1].isoformat(),
                "price": float(data.price.iloc[-1]),
                "band": float(band[-1]),
                "expected": float(ensemble[-1]),
                "probabilities": probs[-1].tolist(),
                "interval": [float(lo[-1]), float(hi[-1])],
                "volatility": float(vol[-1]),
            },
            "fit_end": data.end.iloc[tr[-1]].isoformat(),
            "calibration_end": data.end.iloc[cal[-1]].isoformat(),
            "weights": w.tolist(),
            "depths": depths.tolist(),
            "features": list(z.columns),
            "rows": [
                {
                    "at": data.index[i].isoformat(),
                    "end": data.end.iloc[i].isoformat(),
                    "session": int(data.session.iloc[i]),
                    "actual": float(y[i]),
                    "band": float(band[i]),
                    "returns": {k: float(v[i]) for k, v in pred.items()},
                    "probabilities": {
                        "Ensemble": probs[i].tolist(),
                        "Logistic": logistic[i].tolist(),
                        "Class prior": prior[i].tolist(),
                    },
                    "volatility": float(vol[i]),
                    "vol_method": method,
                    "trailing": float(data.sigma.iloc[i] * np.sqrt(h)),
                    "realized": float(data.realized.iloc[i]),
                    "interval": [float(lo[i]), float(hi[i])],
                }
                for i in test
            ],
        }
    # Scores below this line are reporting and publication gates only.
    errors = {k: rmse(y[test], v[test]) for k, v in pred.items()}
    loss = {
        k: float(log_loss(c[test], p[test], labels=[-1, 0, 1]))
        for k, p in [
            ("Logistic", logistic),
            ("Class prior", prior),
            ("Calibrated", probs),
        ]
    }
    passed = errors["Ensemble"] < min(errors[k] for k in BASE) and loss[
        "Calibrated"
    ] < min(loss["Logistic"], loss["Class prior"])
    explanation = explain(fitted, w, z)
    info = {
        "validation": "Passed baseline checks"
        if passed
        else "Withheld · baseline not beaten",
        "rmse": errors,
        "log_loss": loss,
        "brier": float(
            np.mean(
                np.sum((probs[test] - np.eye(3)[c[test].astype(int) + 1]) ** 2, axis=1)
            )
        ),
        "volatility_model": method,
        "volatility_rmse": rmse(data.realized.to_numpy()[test], vol[test]),
        "coverage": float(np.mean((lo[test] <= y[test]) & (hi[test] >= y[test]))),
        "weights": dict(zip(TREES, w.tolist())),
        "depths": dict(zip(TREES, depths.tolist())),
        "walk_forward": scores,
        "training_end": data.end.iloc[tr[-1]].isoformat(),
        "calibration_start": data.index[cal[0]].isoformat(),
        "calibration_end": data.end.iloc[cal[-1]].isoformat(),
        "test_start": data.index[test[0]].isoformat(),
        "test_end": data.end.iloc[test[-1]].isoformat(),
        "samples": [len(i) for i in (tr, cal, test)],
        "features": list(z.columns),
        "importance": dict(
            zip(
                z.columns,
                (
                    w
                    @ np.array(
                        [
                            model.feature_importances_
                            / max(model.feature_importances_.sum(), 1e-10)
                            for model in fitted
                        ]
                    )
                ).tolist(),
            )
        ),
    }
    price = float(data.price.iloc[-1])
    if passed and min(ensemble[-1], lo[-1]) > -100:
        info["prediction"] = dict(
            current_price=price,
            expected_return=float(ensemble[-1]),
            expected_price=float(price * (1 + ensemble[-1] / 100)),
            probabilities=percentages(probs[-1]),
            interval=[float(price * (1 + a[-1] / 100)) for a in (lo, hi)],
            expected_volatility=float(vol[-1]),
            sideways=float(band[-1]),
            shap_base=float(ensemble[-1] - sum(explanation["shap"].values())),
            **explanation,
        )
    elif passed:
        info["validation"] = "Withheld · invalid price range"
    return info
