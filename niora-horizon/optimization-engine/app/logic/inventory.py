import numpy as np
import pandas as pd
from scipy.stats import norm
import math

class AdvancedInventorySolver:

    @staticmethod
    def apply_constraints(raw_qty: float, pack_size: int, moq: int) -> int:
        """
        Adjusts the raw calculated quantity to meet supplier constraints.
        1. Must be >= Minimum Order Quantity (MOQ).
        2. Must be a multiple of Pack Size.
        """
        if raw_qty <= 0:
            return 0
        
        # 1. Apply MOQ
        # If we need 50 but MOQ is 500, we order 500.
        qty = max(raw_qty, moq)
        
        # 2. Apply Pack Size Rounding (Ceiling)
        # If need 537 and pack_size is 100 -> Order 600
        if pack_size > 1:
            qty = math.ceil(qty / pack_size) * pack_size
            
        return int(qty)
    
    @staticmethod
    def solve(
        forecast_df: pd.DataFrame, 
        policy: pd.Series, 
        unit_price: float
    ) -> dict:
        """
        Calculates Reorder Point (ROP), Safety Stock (SS), and Optimal Order Quantity.
        
        Args:
            forecast_df: DataFrame with columns ['p50', 'p10', 'p90'] for the horizon.
            policy: Series containing inventory parameters (lead_time, abc_class, costs, etc.).
            unit_price: Cost per unit of the drug.
        """
        if forecast_df.empty:
            return {
                "reorder_point": 0, "safety_stock": 0, "recommended_order_qty": 0,
                "status": "NO_DATA", "reason_code": "No forecast available"
            }

        # --- 1. Extract & Sanitize Inputs ---
        L = float(policy.get('lead_time_days', 14))
        sigma_L = float(policy.get('lead_time_std_dev', 0.0)) # Volatility of delivery (days)
        
        current_stock = float(policy.get('current_stock_on_hand', 0))
        min_order = float(policy.get('min_order_qty', 0))
        pack_size = int(policy.get('pack_size', 1))
        supplier_moq = int(policy.get('supplier_moq', 0))

        # --- 2. Dynamic Service Level (ABC Analysis) ---
        # Adjust target based on strategic importance if ABC class is defined
        abc = policy.get('abc_class', 'B')
        target_sl = float(policy.get('service_level_target', 0.95))
        
        if abc == 'A':
            target_sl = max(target_sl, 0.99)  # Critical: Never stock out
        elif abc == 'C':
            target_sl = min(target_sl, 0.85)  # Consumable: Tolerate risk to save cash

        # --- 3. Demand Statistics ---
        # Average Daily Demand (D)
        avg_daily_demand = forecast_df['p50'].mean()
        
        # Daily Demand Variability (sigma_D)
        # We derive standard deviation from the forecast Confidence Intervals (P90 - P10)
        # Assuming normal distribution approx: (P90 - P10) / 3.29
        daily_std_series = (forecast_df['p90'] - forecast_df['p10']) / 3.29
        # Root Mean Square of daily sigmas
        sigma_D = np.sqrt(np.mean(daily_std_series**2))
        
        # --- 4. Total Uncertainty (Sigma_DL) ---
        # "Square Root of Sum of Squares" accounting for both Demand and Supply volatility
        # Formula: sigma_DL = sqrt( L * sigma_D^2  +  D^2 * sigma_L^2 )
        variance_demand = L * (sigma_D**2)
        variance_supply = (avg_daily_demand**2) * (sigma_L**2)
        sigma_DL = np.sqrt(variance_demand + variance_supply)
        
        # --- 5. Safety Stock & ROP ---
        z_score = norm.ppf(target_sl)
        safety_stock = z_score * sigma_DL
        
        demand_during_LT = avg_daily_demand * L
        rop = demand_during_LT + safety_stock
        
        # --- 6. Economic Order Quantity (EOQ) ---
        # Formula: Sqrt( 2 * AnnualDemand * OrderCost / HoldingCost )
        annual_demand = avg_daily_demand * 365
        ordering_cost = float(policy.get('ordering_cost', 50.0))
        
        # Holding cost is usually % of unit price (e.g., 20% per year)
        # Add epsilon 0.01 to avoid DivisionByZero
        holding_cost = (unit_price * float(policy.get('holding_cost_pct', 0.20))) + 0.01
        
        eoq = np.sqrt((2 * annual_demand * ordering_cost) / holding_cost)
        
        # --- 7. Order Decision Logic ---
        order_qty = 0
        status = "OK"
        reason = "ADEQUATE_STOCK"
        
        if current_stock <= rop:
            status = "ORDER_NEEDED"
            
            # Base logic: Order up to ROP + EOQ (or MinOrder)
            # This ensures we cover the deficit AND buy an economic amount
            deficit = rop - current_stock
            
            # If EOQ is tiny (cheap items), respect min_order
            # If EOQ is huge (expensive items), use EOQ
            top_up_qty = max(eoq, min_order)
            
            raw_order_qty = deficit + top_up_qty
            
            # Apply Supplier Constraints (Pack Size, MOQ)
            order_qty = AdvancedInventorySolver.apply_constraints(
                raw_order_qty, pack_size, supplier_moq
            )
            
            # Determine Reason Code
            if current_stock < (rop * 0.5):
                reason = "CRITICAL_LOW_STOCK"
            else:
                reason = "BELOW_ROP_TRIGGER"

        # Check for Overstock (Optional Alert)
        elif current_stock > (rop * 3) and current_stock > (annual_demand / 12):
            status = "OVERSTOCK"
            reason = "EXCESS_INVENTORY"

        return {
            "reorder_point": int(np.ceil(rop)),
            "safety_stock": int(np.ceil(safety_stock)),
            "recommended_order_qty": int(order_qty),
            "status": status,
            "reason_code": reason,
            "metrics": {
                "eoq": int(eoq),
                "annual_demand": int(annual_demand),
                "sigma_total": round(sigma_DL, 2)
            }
        }