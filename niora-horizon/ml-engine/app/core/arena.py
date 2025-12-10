import pandas as pd
import mlflow
import structlog
from app.models.vectorized import VectorizedForecaster  # Stage 3 Baseline
from app.models.advanced import DeepLearningForecaster  # Stage 5 Challenger
from app.core.evaluator import ModelEvaluator

logger = structlog.get_logger()

class ModelArena:
    def __init__(self, facility_id: str):
        self.facility_id = facility_id
        self.baseline = VectorizedForecaster(facility_id)
        self.challenger = DeepLearningForecaster(horizon=30)
        self.evaluator = ModelEvaluator()

    def battle(self, df: pd.DataFrame, run_id: str) -> pd.DataFrame:
        """
        Runs the competition.
        1. Backtest (Last 30 days)
        2. Evaluate Errors
        3. Select Winner
        4. Generate Final Forecast with Winner
        """
        if len(df) < 60:
            # Not enough data for deep learning or backtesting.
            # Default to Baseline without fighting.
            return self._run_baseline_only(df, run_id)

        # 1. Backtest Split
        cutoff_date = df['ds'].max() - pd.Timedelta(days=30)
        train = df[df['ds'] <= cutoff_date]
        test = df[df['ds'] > cutoff_date]

        if test.empty:
             return self._run_baseline_only(df, run_id)

        # 2. Train & Predict on Backtest Set
        # Baseline
        base_pred = self.baseline.forecast(train, horizon=30)
        
        # Challenger (TFT) - Needs standard column names
        chal_input = train.rename(columns={"sku_id": "unique_id"})
        chal_output = self.challenger.fit_predict(chal_input)

        # 3. Evaluate Per SKU
        # We merge predictions with Ground Truth (test set)
        winners = {} # sku_id -> 'baseline' or 'challenger'
        metrics = []

        # Get unique SKUs involved
        skus = test['sku_id'].unique()

        for sku in skus:
            truth = test[test['sku_id'] == sku].sort_values('ds')
            
            # Extract Baseline Prediction
            b_p = base_pred[base_pred['sku_id'] == sku]
            if b_p.empty: continue
            
            # Extract Challenger Prediction
            # NeuralForecast outputs 'unique_id'
            c_p = chal_output[chal_output['unique_id'] == sku] if not chal_output.empty else pd.DataFrame()
            
            # Align Dates
            # (Simplification: Assuming perfect alignment for code brevity. 
            # In prod, use pd.merge_asof or strict indexes)
            
            # Calculate Scores (MAE for P50)
            b_mae = self.evaluator.calculate_mae(truth['y'].values, b_p['yhat'].values[:len(truth)])
            
            c_mae = float('inf')
            if not c_p.empty:
                # TFT col name is 'TFT' usually
                c_vals = c_p['TFT'].values[:len(truth)] if 'TFT' in c_p.columns else np.zeros(len(truth))
                c_mae = self.evaluator.calculate_mae(truth['y'].values, c_vals)

            # Decision Logic
            # Challenger must be at least 5% better to displace the cheap baseline
            if c_mae < (b_mae * 0.95):
                winner = 'challenger'
                best_mae = c_mae
            else:
                winner = 'baseline'
                best_mae = b_mae

            winners[sku] = winner
            
            metrics.append({
                "sku_id": sku,
                "baseline_mae": b_mae,
                "challenger_mae": c_mae,
                "winner": winner
            })

        # Log Evaluation to MLflow
        self._log_arena_results(metrics, run_id)

        # 4. Final Forecast (Retrain winner on FULL data)
        # To save compute, we can just run the winner.
        # For simplicity in this iteration, we run both on full data and filter rows.
        
        final_base = self.baseline.forecast(df, horizon=90)
        final_chal = self.challenger.fit_predict(df.rename(columns={"sku_id": "unique_id"}))
        
        final_results = []
        
        for sku, winner in winners.items():
            if winner == 'baseline':
                subset = final_base[final_base['sku_id'] == sku].copy()
                subset['model_version'] = 'baseline_arima'
            else:
                # Map TFT columns to standard P10/P50/P90
                subset = final_chal[final_chal['unique_id'] == sku].copy()
                subset = subset.rename(columns={
                    "unique_id": "sku_id",
                    "ds": "forecast_date",
                    "TFT": "p50",
                    "TFT-lo-90": "p10",
                    "TFT-hi-90": "p90"
                })
                subset['model_version'] = 'challenger_tft'
            
            final_results.append(subset)
            
        return pd.concat(final_results) if final_results else pd.DataFrame()

    def _run_baseline_only(self, df, run_id):
        logger.info("arena_skip_insufficient_data", facility=self.facility_id)
        res = self.baseline.forecast(df, horizon=90)
        res['model_version'] = 'baseline_arima_default'
        res['run_id'] = run_id
        # Remap columns to standard
        res = res.rename(columns={'ds': 'forecast_date', 'yhat': 'p50', 'yhat_lower': 'p10', 'yhat_upper': 'p90'})
        return res

    def _log_arena_results(self, metrics, run_id):
        if not metrics: return
        df = pd.DataFrame(metrics)
        # Log summary metrics
        mlflow.log_metric("win_rate_challenger", (df['winner'] == 'challenger').mean())
        mlflow.log_metric("avg_mae_improvement", (df['baseline_mae'] - df['challenger_mae']).mean())
        # Log the detailed breakdown as an artifact CSV
        mlflow.log_table(df, f"arena_results_{self.facility_id}.json")