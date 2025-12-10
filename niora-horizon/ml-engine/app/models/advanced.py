import pandas as pd
import numpy as np
import torch
from neuralforecast import NeuralForecast
from neuralforecast.models import TFT, DeepAR
import structlog

logger = structlog.get_logger()

class DeepLearningForecaster:
    def __init__(self, horizon: int = 90):
        self.horizon = horizon
        # Temporal Fusion Transformer (TFT) configuration
        # Capable of interpreting static features and handling multiple time series
        self.models = [
            TFT(
                h=horizon,
                input_size=30,       # Lookback window (30 days)
                loss=None,           # Defaults to DistributionLoss (Quantiles)
                max_steps=500,       # Epochs (kept low for demo, use 1000+ in prod)
                val_check_steps=50,
                early_stop_patience_steps=10,
                scaler_type='robust', # Handle price spikes
                enable_progress_bar=False
            )
        ]
        self.nf = NeuralForecast(models=self.models, freq='D')

    def preprocess(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Converts Polars/SQL data to NeuralForecast format.
        Required cols: [unique_id, ds, y]
        """
        # Ensure standard naming
        if "sku_id" in df.columns:
            df = df.rename(columns={"sku_id": "unique_id"})
        
        # Data Cleaning: Fill negatives and NaNs
        df['y'] = df['y'].clip(lower=0).fillna(0)
        return df

    def fit_predict(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Trains the global model on ALL series in the dataframe and predicts.
        """
        clean_df = self.preprocess(df)
        
        # NeuralForecast handles the global training automatically.
        # It detects multiple unique_ids and learns a shared representation.
        try:
            # Cross-validation allows us to create fitted values without data leakage,
            # but for production inference, we just fit and predict.
            self.nf.fit(df=clean_df)
            forecasts = self.nf.predict()
            
            # Formatting results
            forecasts = forecasts.reset_index()
            # NeuralForecast outputs cols like 'TFT', 'TFT-lo-90', 'TFT-hi-90'
            return forecasts
        except Exception as e:
            logger.error("deep_learning_failed", error=str(e))
            return pd.DataFrame()