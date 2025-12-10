import pandas as pd
import numpy as np
from prophet import Prophet
from statsmodels.tsa.holtwinters import SimpleExpSmoothing
from app.core.interface import ForecasterInterface
import structlog
import logging

# Silence libraries
logging.getLogger('cmdstanpy').setLevel(logging.WARNING)
logging.getLogger('prophet').setLevel(logging.WARNING)
logger = structlog.get_logger()

class RobustForecaster(ForecasterInterface):
    def __init__(self, sku: str, facility: str):
        self.sku = sku
        self.facility = facility
        self.model_name = "prophet"
        self.metrics = {"mae": 0.0}

    def validate(self, test_days=30) -> float:
        """
        Runs a backtest on the last 'test_days' to measure model accuracy.
        Returns Mean Absolute Error (MAE).
        """
        if len(self.history) < (test_days * 2):
            return -1.0 # Not enough data to validate

        # Split Data
        cutoff = self.history['ds'].max() - pd.Timedelta(days=test_days)
        train = self.history[self.history['ds'] <= cutoff]
        test = self.history[self.history['ds'] > cutoff]

        if train.empty or test.empty:
            return -1.0

        # Fit temporary model
        temp_model = Prophet(interval_width=0.90, daily_seasonality=False)
        if len(train) < 180:
            temp_model.weekly_seasonality = False
        
        try:
            temp_model.fit(train)
            future = temp_model.make_future_dataframe(periods=test_days)
            forecast = temp_model.predict(future)
            
            # Merge to compare
            merged = pd.merge(test, forecast[['ds', 'yhat']], on='ds')
            mae = np.mean(np.abs(merged['y'] - merged['yhat']))
            self.metrics["mae"] = mae
            return mae
        except Exception:
            return -1.0

    def _calculate_mae(self, y_true, y_pred):
        return np.mean(np.abs(y_true - y_pred))

    def fit(self, df: pd.DataFrame):
        self.history = df.sort_values('ds')
        
        # Strategy 1: Prophet (Needs > 20 points usually)
        if len(df) >= 20:
            try:
                self.model = Prophet(interval_width=0.90, daily_seasonality=False)
                # Optimization: Disable weekly seasonality if data < 6 months
                if len(df) < 180:
                    self.model.weekly_seasonality = False
                    self.model.add_seasonality(name='monthly', period=30.5, fourier_order=5)
                
                self.model.fit(df)
                return
            except Exception as e:
                logger.warning("prophet_failed_fallback_triggered", sku=self.sku, error=str(e))

        # Strategy 2: Simple Exponential Smoothing (Fallback)
        self.model_name = "fallback_ses"
        try:
            # SES handles level, robust to noise
            # We map input to statsmodels format
            ts_data = df.set_index('ds')['y']
            # Heuristic: fill zeros for smoothing to work better
            ts_data = ts_data.asfreq('D').fillna(0)
            
            self.model = SimpleExpSmoothing(ts_data).fit(optimized=True)
        except Exception as e:
            self.model_name = "fallback_naive"
            self.last_val = df['y'].iloc[-1]

    def predict(self, horizon: int = 90) -> pd.DataFrame:
        future_dates = pd.date_range(
            start=self.history['ds'].max() + pd.Timedelta(days=1),
            periods=horizon
        )
        
        if self.model_name == "prophet":
            future = self.model.make_future_dataframe(periods=horizon)
            fcst = self.model.predict(future)
            # Slice only the future part
            res = fcst[['ds', 'yhat', 'yhat_lower', 'yhat_upper']].tail(horizon)
            
        elif self.model_name == "fallback_ses":
            # SES gives point forecast, we approximate intervals
            preds = self.model.forecast(horizon)
            std_dev = self.history['y'].std() + 1e-6
            
            res = pd.DataFrame({
                'ds': future_dates,
                'yhat': preds.values,
                'yhat_lower': np.maximum(0, preds.values - 1.96 * std_dev), # P10 approx
                'yhat_upper': preds.values + 1.96 * std_dev                 # P90 approx
            })
            
        else: # Naive
            res = pd.DataFrame({
                'ds': future_dates,
                'yhat': self.last_val,
                'yhat_lower': self.last_val * 0.8,
                'yhat_upper': self.last_val * 1.2
            })

        # Final Safety Clip
        res['yhat'] = res['yhat'].clip(lower=0)
        res['yhat_lower'] = res['yhat_lower'].clip(lower=0)
        res['yhat_upper'] = res['yhat_upper'].clip(lower=0)
        
        return res