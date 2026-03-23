from pathlib import Path
import pandas as pd
import json


INTERMEDIATE = Path("data/intermediate/intermediate_data.csv")
FEATURES = Path("data/features")
FEATURES.mkdir(parents = True, exist_ok = True)
FEATURES = FEATURES / "clean.csv"
FEATURES_COLUMNS = Path("config/features_v1.json")

def load_intermediate(INTERMEDIATE : Path) -> pd.DataFrame:
    df = pd.read_csv(INTERMEDIATE, low_memory = False, parse_dates = ["Date"])
    df = df.sort_values(["Store", "Date"])
    return df
    
def add_lag_features(df : pd.DataFrame, lags = [1, 7, 14]) -> pd.DataFrame:
    df = df.copy()
    for lag in lags:
        df[f"Sales_lag_{lag}"] = (df.groupby("Store")["Sales"].shift(lag))
    return df
    

def add_rolling_features(df : pd.DataFrame, windows = [1, 7, 14]) -> pd.DataFrame:
    df = df.copy()
    for w in windows:
        df[f"Sales_roll_mean_{w}"] = (df.groupby("Store")["Sales"].shift(1).rolling(w).mean())
    return df
    
    
def drop_nan(df : pd.DataFrame) -> pd.DataFrame:
    return df.dropna()
    
    
def acepted_columns(df : pd.DataFrame, FEATURES_COLUMNS : Path) -> pd.DataFrame:
    with open(FEATURES_COLUMNS, "r") as f:
        schema_columns = json.load(f)
        
    columns = schema_columns["selected_features"] + [schema_columns["target"]] + ["Date", "Store"]
    
    df = df[columns]
    
    return df
    
    
def save_features(df: pd.DataFrame):
    df.to_csv(FEATURES, index = False)
    return 0
    
    
def main():
    df = load_intermediate(INTERMEDIATE)
    
    df = add_lag_features(df, lags = [1, 7, 14])
    df = add_rolling_features(df, windows = [1])
    
    df = drop_nan(df)
    
    df = acepted_columns(df, FEATURES_COLUMNS)
    
    save_features(df)
    
    
if __name__ == "__main__":
    main()
