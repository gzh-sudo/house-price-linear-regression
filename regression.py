"""Core data preparation and linear-regression routines for the house demo."""

from __future__ import annotations

import json
import math
import statistics
from pathlib import Path
from typing import Any, Iterable


def regression_step(
    x: list[float],
    y: list[float],
    w: float,
    b: float,
    rate: float,
) -> tuple[float, float]:
    """Run one full-batch gradient-descent update for MSE / 2."""
    if len(x) != len(y):
        raise ValueError("x and y must have the same length")
    if not x:
        raise ValueError("at least one training sample is required")

    # 损失取 MSE/2，所以求导后可以约去平方带来的 2。
    errors = [w * value + b - target for value, target in zip(x, y)]
    dw = sum(error * value for error, value in zip(errors, x)) / len(x)
    db = sum(errors) / len(x)
    # 同时用旧参数算两个梯度，再沿梯度的反方向更新。
    return w - rate * dw, b - rate * db


def regression_metrics(
    actual: Iterable[float],
    predicted: Iterable[float],
) -> dict[str, float | None]:
    """Calculate mean squared error and the coefficient of determination."""
    actual_values = list(actual)
    predicted_values = list(predicted)
    if len(actual_values) != len(predicted_values):
        raise ValueError("actual and predicted must have the same length")
    if not actual_values:
        raise ValueError("at least one value is required")

    mean = sum(actual_values) / len(actual_values)
    error = sum(
        (a - p) ** 2 for a, p in zip(actual_values, predicted_values)
    )
    baseline = sum((a - mean) ** 2 for a in actual_values)
    return {
        "mse": error / len(actual_values),
        "r2": 1 - error / baseline if baseline else None,
    }


def load_house_records(path: str | Path) -> list[dict[str, Any]]:
    with Path(path).open(encoding="utf-8") as source:
        payload = json.load(source)
    houses = payload.get("houses")
    if not isinstance(houses, list) or not houses:
        raise ValueError("data.json does not contain a non-empty houses list")
    return houses


def prepare_dataset(
    houses: list[dict[str, Any]],
    drop_typo: bool = True,
) -> dict[str, Any]:
    """Fill missing areas and scale the feature using training statistics."""
    training_pool = [
        house
        for house in houses
        if house.get("split") == "train"
        and not (drop_typo and house.get("typo") is True)
    ]
    valid_areas = [
        float(house["area"])
        for house in training_pool
        if house.get("area") is not None
    ]
    if len(valid_areas) < 2:
        raise ValueError("not enough valid training areas")

    median_area = statistics.median(valid_areas)
    scaled_training_areas = [
        median_area if house.get("area") is None else float(house["area"])
        for house in training_pool
    ]
    mean_area = statistics.mean(scaled_training_areas)
    std_area = statistics.pstdev(scaled_training_areas)
    if std_area == 0:
        raise ValueError("training area standard deviation must be positive")

    rows: list[dict[str, Any]] = []
    train_rows: list[dict[str, Any]] = []
    test_rows: list[dict[str, Any]] = []

    for index, house in enumerate(houses):
        area_missing = house.get("area") is None
        area = median_area if area_missing else float(house["area"])
        price = float(house["price"])
        is_typo = house.get("typo") is True
        excluded = bool(drop_typo and is_typo)
        split = str(house.get("split", "train"))

        row = {
            "id": index,
            "area": area,
            "raw_area": None if area_missing else area,
            "price": price,
            "split": split,
            "imputed": area_missing,
            "typo": is_typo,
            "excluded": excluded,
        }

        if not excluded and split == "train":
            train_rows.append(row)
        elif not excluded and split == "test":
            test_rows.append(row)
        rows.append(row)

    if len(train_rows) < 2:
        raise ValueError("not enough usable training rows")
    if not test_rows:
        raise ValueError("the test split is empty")

    visible_rows = [row for row in rows if not row["excluded"]]
    max_visible_price = max(row["price"] for row in visible_rows)
    max_visible_area = max(
        [row["area"] for row in visible_rows] + [160.0]
    )

    return {
        "rows": rows,
        "train_rows": train_rows,
        "test_rows": test_rows,
        "median_area": median_area,
        "mean_area": mean_area,
        "std_area": std_area,
        "x_domain": [0.0, float(math.ceil((max_visible_area + 8) / 10) * 10)],
        "y_domain": [
            0.0,
            float(max(400, math.ceil((max_visible_price + 30) / 50) * 50)),
        ],
        "counts": {
            "total": len(rows),
            "train": len(train_rows),
            "test": len(test_rows),
            "imputed": sum(row["imputed"] for row in rows),
            "excluded": sum(row["excluded"] for row in rows),
        },
    }


def predict_price(area: float, w: float, b: float, dataset: dict[str, Any]) -> float:
    area_scaled = (area - dataset["mean_area"]) / dataset["std_area"]
    return 100 * (w * area_scaled + b)


def build_training_response(
    houses: list[dict[str, Any]],
    learning_rate: float = 0.18,
    updates: int = 25,
    drop_typo: bool = True,
) -> dict[str, Any]:
    if not 0.001 <= learning_rate <= 1:
        raise ValueError("learning_rate must be between 0.001 and 1")
    if not 0 <= updates <= 500:
        raise ValueError("updates must be between 0 and 500")

    dataset = prepare_dataset(houses, drop_typo=drop_typo)
    x_train = [
        (row["area"] - dataset["mean_area"]) / dataset["std_area"]
        for row in dataset["train_rows"]
    ]
    y_train = [row["price"] / 100 for row in dataset["train_rows"]]

    w = 0.0
    b = 0.0
    history: list[dict[str, Any]] = []

    for step in range(updates + 1):
        train_predictions = [w * value + b for value in x_train]
        train_metrics = regression_metrics(y_train, train_predictions)

        test_actual = [row["price"] for row in dataset["test_rows"]]
        test_predictions = [
            predict_price(row["area"], w, b, dataset)
            for row in dataset["test_rows"]
        ]
        test_metrics = regression_metrics(test_actual, test_predictions)

        history.append(
            {
                "step": step,
                "w": w,
                "b": b,
                "train_mse_scaled": train_metrics["mse"],
                "test_mse": test_metrics["mse"],
                "test_r2": test_metrics["r2"],
            }
        )

        if step < updates:
            w, b = regression_step(x_train, y_train, w, b, learning_rate)

    public_rows = [
        {
            "id": row["id"],
            "area": round(row["area"], 2),
            "price": row["price"],
            "split": row["split"],
            "imputed": row["imputed"],
            "typo": row["typo"],
            "excluded": row["excluded"],
        }
        for row in dataset["rows"]
    ]

    return {
        "dataset": {
            "rows": public_rows,
            "median_area": dataset["median_area"],
            "mean_area": dataset["mean_area"],
            "std_area": dataset["std_area"],
            "x_domain": dataset["x_domain"],
            "y_domain": dataset["y_domain"],
            "counts": dataset["counts"],
        },
        "settings": {
            "learning_rate": learning_rate,
            "updates": updates,
            "drop_typo": drop_typo,
        },
        "history": history,
        "recommended_area": 98.0,
    }
