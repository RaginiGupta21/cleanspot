"""Geographic hotspot detection with DBSCAN on the haversine metric.

Why DBSCAN? Waste hotspots have irregular shapes, we don't know how many there are, and many
reports are one-off strays. DBSCAN needs no preset k and labels strays as noise (-1).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN
from sklearn.metrics import silhouette_score
from sklearn.neighbors import NearestNeighbors

from config import settings
from services.geo import EARTH_R_M, haversine_m


def _radians(df: pd.DataFrame) -> np.ndarray:
    return np.radians(df[["latitude", "longitude"]].to_numpy(dtype=float))


def detect(df: pd.DataFrame, eps_m: float = settings.DBSCAN_EPS_M,
           min_samples: int = settings.DBSCAN_MIN_SAMPLES) -> np.ndarray:
    """Cluster labels aligned with df rows (-1 = noise / isolated report)."""
    if len(df) == 0:
        return np.array([], dtype=int)
    model = DBSCAN(eps=eps_m / EARTH_R_M, min_samples=min_samples, metric="haversine", algorithm="ball_tree")
    return model.fit_predict(_radians(df))


def metrics(df: pd.DataFrame, labels: np.ndarray) -> dict:
    n = len(labels)
    mask = labels >= 0
    k = len(set(labels[mask]))
    sil = None
    if k >= 2 and mask.sum() > k:
        sil = float(silhouette_score(_radians(df)[mask], labels[mask], metric="haversine"))
    return dict(n_clusters=k, noise_ratio=float((~mask).mean()) if n else 0.0, silhouette=sil)


def k_distance(df: pd.DataFrame, k: int = settings.DBSCAN_MIN_SAMPLES) -> np.ndarray:
    """Sorted distance (m) to each point's k-th neighbour. The 'elbow' suggests eps."""
    if len(df) < k:
        return np.array([])
    nn = NearestNeighbors(n_neighbors=k, metric="haversine").fit(_radians(df))
    dist, _ = nn.kneighbors(_radians(df))
    return np.sort(dist[:, -1] * EARTH_R_M)


def tune_eps(df: pd.DataFrame, grid=(30, 50, 75, 100, 150, 200), min_samples: int = settings.DBSCAN_MIN_SAMPLES) -> pd.DataFrame:
    rows = []
    for eps in grid:
        lab = detect(df, eps, min_samples)
        m = metrics(df, lab)
        rows.append(dict(eps_m=eps, **m))
    return pd.DataFrame(rows)


def group_locations(df: pd.DataFrame, labels: np.ndarray) -> list[dict]:
    """Turn labels into location groups. Each DBSCAN noise point becomes its own 'isolated' location."""
    groups = []
    for lab in sorted(set(labels[labels >= 0])):
        groups.append(dict(cluster_label=int(lab), idx=np.where(labels == lab)[0]))
    for i in np.where(labels < 0)[0]:
        groups.append(dict(cluster_label=-1, idx=np.array([i])))
    for g in groups:
        sub = df.iloc[g["idx"]]
        lat, lon = float(sub["latitude"].mean()), float(sub["longitude"].mean())
        r = float(np.max(haversine_m(lat, lon, sub["latitude"].to_numpy(), sub["longitude"].to_numpy())))
        g.update(centroid_lat=lat, centroid_lon=lon, radius_m=max(r, 15.0))
    return groups


def cluster_recovery(centers: list[tuple[float, float]], found: list[tuple[float, float]], tol_m: float = 100) -> float:
    """Share of planted hotspot centres that have a detected centroid within tol_m (for validation)."""
    if not centers:
        return 1.0
    hits = 0
    for c in centers:
        if any(float(haversine_m(c[0], c[1], f[0], f[1])) <= tol_m for f in found):
            hits += 1
    return hits / len(centers)
