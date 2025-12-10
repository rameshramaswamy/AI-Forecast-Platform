import pandas as pd
import numpy as np
from statsforecast import StatsForecast
from statsforecast.models import AutoARIMA, ETS, Naive
from app.core.config import settings
import structlog

logger = structlog.get_logger()

class VectorizedForecaster:
    def __init__(self, facility_id: str):
        self.facility_id = facility_id
        # Define a pool of models. StatsForecast picks the best one per SKU automatically.
        self.models = [
            AutoARIMA(season_length=7), # Good for trend + weekly patterns
            ETS(season_length=7, model='ZXZ'), # Error, Trend, Seasonality
            Naive() # Baseline fallback
        ]
        self.sf = StatsForecast(
            models=self.models,
            freq='D',
            n_jobs=1, # We handle parallelism at the facility level in main.py
            fallback_model=Naive() 
        )

    def preprocess(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Input: Polars/Pandas DF with columns [sku_id, ds, y]
        Output: Pandas DF formatted for StatsForecast [unique_id, ds, y]
        """
        # 1. Rename columns to Nixtla standard
        df = df.rename(columns={"sku_id": "unique_id"})
        
        # 2. Outlier Removal (Optimization 3)
        # Clip values > 3 standard deviations (Panic Buying)
        # We do this vectorized using GroupBy
        means = df.groupby('unique_id')['y'].transform('mean')
        stds = df.groupby('unique_id')['y'].transform('std')
        upper_limit = means + (3 * stds)
        
        df['y'] = np.where(df['y'] > upper_limit, upper_limit, df['y'])
        return df

    def forecast(self, df: pd.DataFrame, horizon: int = 90) -> pd.DataFrame:
        """
        Trains models for ALL SKUs in the facility simultaneously.
        """
        if df.empty:
            return pd.DataFrame()

        # Format Data
        clean_df = self.preprocess(df)
        
        # Fit & Predict (The heavy lifting)
        # StatsForecast calculates arrays for all SKUs in C-speed
        forecasts = self.sf.forecast(df=clean_df, h=horizon, level=[90])
        
        # Post-process results
        forecasts = forecasts.reset_index()
        forecasts = forecasts.rename(columns={
            "unique_id": "sku_id",
            "AutoARIMA": "yhat", # Primary model
            "AutoARIMA-lo-90": "yhat_lower",
            "AutoARIMA-hi-90": "yhat_upper"
        })
        
        # Fill NaNs or negatives
        cols_to_fix = ['yhat', 'yhat_lower', 'yhat_upper']
        for col in cols_to_fix:
            forecasts[col] = forecasts[col].clip(lower=0).fillna(0)
            
        return forecasts