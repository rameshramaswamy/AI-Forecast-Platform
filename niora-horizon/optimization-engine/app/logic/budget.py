import pandas as pd

class BudgetOptimizer:
    @staticmethod
    def apply_budget_constraint(
        recommendations: list[dict], 
        total_budget: float,
        unit_prices: dict
    ) -> list[dict]:
        """
        Prioritizes orders based on Risk-Adjusted Value.
        """
        if total_budget <= 0:
            return recommendations # No constraint logic applied

        # 1. Enrich with Cost info
        for rec in recommendations:
            price = unit_prices.get(rec['sku_id'], 0.0)
            qty = rec['recommended_order_qty']
            rec['estimated_cost'] = qty * price
            
            # Metric: "Value at Risk" per dollar spent
            # If I spend $1, how much risk do I remove?
            # Priority = (Risk Prob * ABC_Class_Weight)
            # For simplicity, we use Risk Probability directly.
            rec['priority_score'] = rec['stockout_risk_prob']

        # 2. Sort by Priority (Highest Risk First)
        recommendations.sort(key=lambda x: x['priority_score'], reverse=True)

        # 3. Allocate Budget
        spent = 0.0
        for rec in recommendations:
            cost = rec['estimated_cost']
            
            if rec['status'] != "ORDER_NEEDED":
                continue

            if (spent + cost) <= total_budget:
                spent += cost
                rec['budget_approved'] = True
            else:
                # OPTIONAL: Partial ordering
                # remaining = total_budget - spent
                # rec['recommended_order_qty'] = int(remaining / unit_prices[rec['sku_id']])
                
                rec['budget_approved'] = False
                rec['status'] = "DEFERRED_BUDGET"
                rec['recommended_order_qty'] = 0 # Don't order
                
        return recommendations