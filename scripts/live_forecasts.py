"""Create causal, one-hour-ahead CPU forecasts from the live aggregate feed."""
from datetime import datetime, timedelta, timezone


def parse_hour(row):
    return datetime.fromisoformat(row["hour"]).astimezone(timezone.utc)


def features(values, counts, end, include_counts):
    history = values[end - 24:end]
    volume = counts[end - 24:end]
    score_features = [history[-lag] for lag in (1, 2, 3, 6, 12, 24)]
    score_features += [sum(history[-3:]) / 3, sum(history[-6:]) / 6]
    if include_counts:
        score_features += [volume[-lag] for lag in (1, 3, 6, 12, 24)]
        score_features.append(sum(volume[-6:]) / 6)
    return score_features


def solve(matrix, target):
    size = len(target)
    augmented = [list(matrix[i]) + [target[i]] for i in range(size)]
    for column in range(size):
        pivot = max(range(column, size), key=lambda row: abs(augmented[row][column]))
        if abs(augmented[pivot][column]) < 1e-12:
            augmented[column][column] += 1e-8
            pivot = column
        augmented[column], augmented[pivot] = augmented[pivot], augmented[column]
        divisor = augmented[column][column]
        augmented[column] = [value / divisor for value in augmented[column]]
        for row in range(size):
            if row == column:
                continue
            factor = augmented[row][column]
            augmented[row] = [a - factor * b for a, b in zip(augmented[row], augmented[column])]
    return [augmented[i][-1] for i in range(size)]


def ridge(training, outcomes, current):
    means = [sum(row[j] for row in training) / len(training) for j in range(len(current))]
    scales = []
    for j, mean in enumerate(means):
        variance = sum((row[j] - mean) ** 2 for row in training) / len(training)
        scales.append(variance ** .5 or 1.0)
    design = [[1.0] + [(row[j] - means[j]) / scales[j] for j in range(len(current))]
              for row in training]
    query = [1.0] + [(value - means[j]) / scales[j] for j, value in enumerate(current)]
    width = len(query)
    normal = [[sum(row[i] * row[j] for row in design) for j in range(width)] for i in range(width)]
    response = [sum(row[i] * y for row, y in zip(design, outcomes)) for i in range(width)]
    for i in range(1, width):
        normal[i][i] += 10.0
    return max(-1.0, min(1.0, sum(a * b for a, b in zip(solve(normal, response), query))))


def append_forecasts(feed, issued):
    """Write one next-hour prediction per topic, based on prior complete hours."""
    issued = issued.astimezone(timezone.utc)
    # Once a target sample arrives, preserve when it became observable on the
    # forecast that predicted it. This keeps forecast availability auditable.
    rows_by_topic = {}
    for row in feed["rows"]:
        rows_by_topic.setdefault(row["topic"], []).append(row)
    for rows in rows_by_topic.values():
        by_hour = {parse_hour(row): row for row in rows}
        for origin in rows:
            forecast = origin.get("forecast")
            if not forecast or forecast.get("status") != "ready":
                continue
            target = by_hour.get(datetime.fromisoformat(forecast["target_hour"]).astimezone(timezone.utc))
            if not target or target.get("status") != "complete" or not target.get("counts"):
                continue
            target_available = datetime.fromisoformat(target["fetched_at"]).astimezone(timezone.utc)
            target_start = parse_hour(target)
            forecast["target_available_at"] = target_available.isoformat()
            forecast["target_latency_seconds"] = round((target_available - target_start).total_seconds(), 3)

    for topic in sorted({row["topic"] for row in feed["rows"]}):
        rows = sorted((row for row in feed["rows"] if row["topic"] == topic), key=parse_hour)
        rows = [row for row in rows if row.get("status") == "complete" and row.get("counts") and row["usable"] >= 12]
        if not rows:
            continue
        latest = parse_hour(rows[-1])
        if latest + timedelta(hours=1) <= issued:
            # The first-minute target has already passed. Wait for the next live forecast origin.
            continue
        if any(row.get("forecast", {}).get("target_hour") == (latest + timedelta(hours=1)).isoformat() for row in rows):
            continue
        # Convert class totals to the exact net score used by the live dashboard.
        values = [(r["counts"][2] - r["counts"][0]) / 12 for r in rows]
        counts = [r["usable"] for r in rows]
        # Do not bridge gaps. Use only the contiguous suffix ending at the latest hour.
        start = len(rows) - 1
        while start > 0 and parse_hour(rows[start]) - parse_hour(rows[start - 1]) == timedelta(hours=1):
            start -= 1
        values, counts = values[start:], counts[start:]
        if len(values) < 24:
            rows[-1]["forecast"] = dict(status="warming_up", issued_at=issued.isoformat(),
                                        input_cutoff=latest.isoformat(), target_hour=(latest + timedelta(hours=1)).isoformat(),
                                        history_hours=len(values), predictions={})
            continue
        window = values[-24:]
        input_available = max(datetime.fromisoformat(row["fetched_at"]).astimezone(timezone.utc)
                              for row in rows[-24:])
        prediction = {"last_value": window[-1], "trailing_mean": sum(window) / 24}
        if len(values) >= 36:
            train_y = values[24:-1]
            train_x_plain = [features(values, counts, i, False) for i in range(24, len(values) - 1)]
            train_x_counts = [features(values, counts, i, True) for i in range(24, len(values) - 1)]
            if len(train_y) >= 12:
                prediction["ridge_no_counts"] = ridge(train_x_plain, train_y, features(values, counts, len(values), False))
                prediction["ridge_with_counts"] = ridge(train_x_counts, train_y, features(values, counts, len(values), True))
        rows[-1]["forecast"] = dict(status="ready", issued_at=issued.isoformat(),
                                    input_cutoff=latest.isoformat(), target_hour=(latest + timedelta(hours=1)).isoformat(),
                                    input_available_at=input_available.isoformat(),
                                    input_to_issue_seconds=round((issued - input_available).total_seconds(), 3),
                                    history_hours=24, predictions=prediction)
