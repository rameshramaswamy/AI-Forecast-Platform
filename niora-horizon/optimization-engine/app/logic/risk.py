import numpy as np
from numba import jit

class VectorizedRiskEngine:
    @staticmethod
    @jit(nopython=True, cache=True) # <--- The Optimization
    def fast_simulate(means: np.ndarray, std_devs: np.ndarray, current_stock: float, sims: int):
        """
        Numba-compiled kernel. Cannot use pandas here, only numpy arrays.
        """
        count = 0
        days = means.shape[0]
        
        for i in range(sims):
            total_demand = 0.0
            for d in range(days):
                # Generate demand for day d
                val = np.random.normal(means[d], std_devs[d])
                if val > 0:
                    total_demand += val
            
            if total_demand > current_stock:
                count += 1
                
        return count / sims

    @staticmethod
    def calculate_stockout_risk(means, std_devs, current_stock, simulations=2000):
        # Wrapper to call the JIT function
        return VectorizedRiskEngine.fast_simulate(
            means.astype(np.float64), 
            std_devs.astype(np.float64), 
            float(current_stock), 
            int(simulations)
        )