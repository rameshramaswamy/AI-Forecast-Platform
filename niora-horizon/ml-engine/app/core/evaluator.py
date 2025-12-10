import numpy as np
import pandas as pd

class ModelEvaluator:
    @staticmethod
    def calculate_mae(y_true, y_pred):
        return np.mean(np.abs(y_true - y_pred))

    @staticmethod
    def calculate_wql(y_true, q10_pred, q50_pred, q90_pred):
        """
        Weighted Quantile Loss: Measures how good the uncertainty intervals are.
        Crucial for pharmaceutical safety stock calculation.
        """
        def quantile_loss(q, y, pred):
            err = y - pred
            return np.maximum(q * err, (q - 1) * err).mean()

        loss_10 = quantile_loss(0.1, y_true, q10_pred)
        loss_50 = quantile_loss(0.5, y_true, q50_pred)
        loss_90 = quantile_loss(0.9, y_true, q90_pred)
        
        return (loss_10 + loss_50 + loss_90) / 3.0