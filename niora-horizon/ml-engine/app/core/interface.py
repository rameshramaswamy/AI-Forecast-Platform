from abc import ABC, abstractmethod
import pandas as pd

class ForecasterInterface(ABC):
    @abstractmethod
    def fit(self, df: pd.DataFrame):
        """Train the model. df must have 'ds' (date) and 'y' (target) columns."""
        pass

    @abstractmethod
    def predict(self, horizon: int) -> pd.DataFrame:
        """
        Generate forecast.
        Returns DataFrame with columns: ['ds', 'yhat', 'yhat_lower', 'yhat_upper']
        """
        pass