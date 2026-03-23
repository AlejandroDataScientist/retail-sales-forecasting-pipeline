from pathlib import Path
import pandas as pd
import json
import numpy as np
from typing import Tuple
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.model_selection import cross_val_score
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error
import logging
import joblib


logging.basicConfig(level = logging.INFO, format = "%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger(__name__)

CLEAN = Path("data/features/clean.csv")
PARAM = Path("config/parameters_v1.json")
FEATURES_COLUMNS = Path("config/features_v1.json")

DEFAULT_MODEL = Path("results/model")
DEFAULT_MODEL.mkdir(parents = True, exist_ok = True)



def load_clean(CLEAN : Path) -> pd.DataFrame:
    df = pd.read_csv(CLEAN, low_memory = False,  parse_dates = ["Date"])
    return df
    
    
def load_parameters(PARAM : Path) -> dict:
    with open(PARAM, "r") as f:
        parameters_schema = json.load(f)
        
    parameters = parameters_schema["selected_parameters"]
    
    return parameters[0]
    
    
def load_tarjet(FEATURES_COLUMNS : Path) -> str:
    with open(FEATURES_COLUMNS, "r") as f:
        schema_columns = json.load(f)
        
    tarjet = schema_columns["target"]

    return tarjet
    


def temporal_split(df : pd.DataFrame, date_col : str, train_end : str, val_end : str | None = None) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame |None]:

    df = df.copy()
    df[date_col] = pd.to_datetime(df[date_col])
    
    train = df[df[date_col] < pd.to_datetime(train_end)].copy()
    
    if val_end is None:
        test = df[df[date_col] >= pd.to_datetime(train_end)].copy()
        return train, test, None
        
    val_end_dt = pd.to_datetime(val_end)
    val = df[(df[date_col] >= pd.to_datetime(train_end)) & (df[date_col] < val_end_dt)].copy()
    test = df[df[date_col] >= val_end_dt].copy()
    return train.drop(columns = date_col), val.drop(columns = date_col), test.drop(columns = date_col)
    



def preprocessor_pipe(param, pass_columns) -> Pipeline:

    numeric_preprocessing = Pipeline([("imputer", SimpleImputer(strategy = "constant", fill_value = 0)), 
                                      ("scaler", StandardScaler())])

    preprocessor = ColumnTransformer([
                                      ("num", numeric_preprocessing, pass_columns)
                                     ])

    base_model = GradientBoostingRegressor(**param)
    
    full_pipeline = Pipeline([
                              ("preprocessor", preprocessor),
                              ("model", base_model)
                             ])
                
    return full_pipeline
                             
                             
def main():        
    df = load_clean(CLEAN)      
    param = load_parameters(PARAM)
    train, val, test = temporal_split(df, date_col = "Date", train_end = "2015-01-01", val_end = "2015-05-01")
    
    pass_columns = df.columns.tolist()
    pass_columns.remove("Sales")
    pass_columns.remove("Date")
    
    pipe_full = preprocessor_pipe(param, pass_columns)

    
    tarjet_col = load_tarjet(FEATURES_COLUMNS)

    X_train = train.drop(columns = [tarjet_col])
    y_train = train[tarjet_col]
    
    X_val = val.drop(columns = [tarjet_col])
    y_val = val[tarjet_col]
    
    X_test = test.drop(columns = [tarjet_col])
    y_test = test[tarjet_col]

    pipe_full.fit(X_train, y_train)
    
    preds = pipe_full.predict(X_val)
    
    mae = mean_absolute_error(y_val, preds)
    rmse = np.sqrt(mean_squared_error(y_val, preds))
    
    logger.info(f"validation MAE: {mae:4f}")
    logger.info(f"validation RMSE: {rmse:4f}")
    
    metrics = {"validation mae" : float(mae), "validation rmse" : float(rmse)}
    with open(DEFAULT_MODEL / "metrics.json", "w") as f:
        json.dump(metrics, f, indent = 2)
        
    joblib.dump(pipe_full, DEFAULT_MODEL / "model_v1.joblib")
    
    
if __name__ == "__main__":
    main()
