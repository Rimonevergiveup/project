"""
AI-specific helper utilities.
Contains functions for image pre-processing, cropping, and vector operations.
"""
from typing import List
import numpy as np

def normalize_l2(vector: np.ndarray) -> np.ndarray:
    """
    Normalizes a numpy array vector using L2 normalization.
    """
    norm = np.linalg.norm(vector)
    if norm == 0:
        return vector
    return vector / norm


def cosine_similarity(v1: np.ndarray, v2: np.ndarray) -> float:
    """
    Calculates cosine similarity between two normalized/unnormalized vectors.
    """
    v1_norm = normalize_l2(v1)
    v2_norm = normalize_l2(v2)
    return float(np.dot(v1_norm, v2_norm))
