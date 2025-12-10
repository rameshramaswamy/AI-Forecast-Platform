import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import uuid
import random

# Configuration
HOSPITALS = ["HOSP_ACCRA_GEN", "HOSP_KUMASI_CENTRAL", "HOSP_TAMALE_WEST"]
DRUGS = [
    {"sku": "SKU_MALARIA_ACT", "base": 500, "seasonality": True, "price": 5.50},
    {"sku": "SKU_AMOXICILLIN", "base": 1200, "seasonality": False, "price": 2.10},
    {"sku": "SKU_PARACETAMOL", "base": 5000, "seasonality": False, "price": 0.05},
    {"sku": "SKU_INSULIN_GLAR", "base": 100, "seasonality": False, "price": 15.00},
]
START_DATE = datetime.now() - timedelta(days=730) # 2 Years history
DAYS = 730

def generate_series(base_demand, seasonality, days):
    time_idx = np.arange(days)
    
    # 1. Trend (Slight linear growth)
    trend = time_idx * (base_demand * 0.0005)
    
    # 2. Seasonality (Sine wave for Malaria - rainy season)
    season = np.zeros(days)
    if seasonality:
        season = np.sin(time_idx * (2 * np.pi / 365)) * (base_demand * 0.4)
    
    # 3. Noise (Random fluctuations)
    noise = np.random.normal(0, base_demand * 0.1, days)
    
    # 4. Outliers (Supply shocks / Epidemics)
    final_demand = base_demand + trend + season + noise
    
    # Random spikes (Panic buying)
    if random.random() > 0.8:
        spike_indices = np.random.choice(days, 5)
        final_demand[spike_indices] *= 2.5

    # Ensure no negative demand
    return np.maximum(final_demand, 0).astype(int)

def main():
    print("💊 Generating Synthetic Hospital Data...")
    records = []
    
    for hosp in HOSPITALS:
        for drug in DRUGS:
            demand = generate_series(drug["base"], drug["seasonality"], DAYS)
            
            for i in range(DAYS):
                date = START_DATE + timedelta(days=i)
                # Introduce censorship (Stockouts): 5% chance sales are 0 despite demand
                qty = demand[i]
                if random.random() < 0.05:
                    qty = 0 
                
                records.append({
                    "sku_id": drug["sku"],
                    "facility_id": hosp,
                    "timestamp": date.isoformat(),
                    "quantity": qty,
                    "unit_price": drug["price"],
                    "data_source": "SYNTHETIC_V1"
                })

    df = pd.DataFrame(records)
    filename = f"synthetic_sales_{uuid.uuid4().hex[:8]}.csv"
    df.to_csv(filename, index=False)
    print(f"✅ Generated {len(df)} rows in {filename}")

if __name__ == "__main__":
    main()