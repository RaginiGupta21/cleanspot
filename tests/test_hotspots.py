import numpy as np

from analytics import hotspots
from analytics.synthetic import generate


def test_planted_hotspots_recovered():
    data = generate(seed=7)
    df = data["reports"]
    df = df[df.status != "rejected"].reset_index(drop=True)
    labels = hotspots.detect(df, eps_m=75, min_samples=3)
    found = [(g["centroid_lat"], g["centroid_lon"]) for g in hotspots.group_locations(df, labels) if g["cluster_label"] >= 0]
    assert hotspots.cluster_recovery(data["centers"], found, tol_m=100) == 1.0


def test_noise_labelled_and_grouped_individually():
    import pandas as pd
    df = pd.DataFrame({"latitude": [28.6, 28.6001, 28.6002, 28.7], "longitude": [77.2] * 3 + [77.3]})
    labels = hotspots.detect(df, 50, 3)
    assert list(labels) == [0, 0, 0, -1]
    groups = hotspots.group_locations(df, labels)
    assert len(groups) == 2 and groups[1]["cluster_label"] == -1 and groups[1]["radius_m"] >= 15


def test_empty_and_tiny_inputs():
    import pandas as pd
    empty = pd.DataFrame({"latitude": [], "longitude": []})
    assert len(hotspots.detect(empty)) == 0
    one = pd.DataFrame({"latitude": [28.6], "longitude": [77.2]})
    assert list(hotspots.detect(one)) == [-1]
    assert hotspots.k_distance(one, 3).size == 0


def test_metrics_shape():
    data = generate(seed=3)["reports"]
    m = hotspots.metrics(data, hotspots.detect(data))
    assert m["n_clusters"] >= 4 and 0 <= m["noise_ratio"] <= 1
    assert m["silhouette"] is None or -1 <= m["silhouette"] <= 1
