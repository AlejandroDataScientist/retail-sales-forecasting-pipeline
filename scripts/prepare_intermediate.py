from pathlib import Path
import json
import logging
import pandas as pd
from datetime import datetime


DEFAULT_INTERMEDIATE = Path("data/intermediate")
DEFAULT_INTERMEDIATE.mkdir(parents = True, exist_ok = True)
DEFAULT_INTERMEDIATE = DEFAULT_INTERMEDIATE / "intermediate_data.csv"
DEFAULT_SCHEMA = Path("config/schema.json")
DEFAULT_POLICY = Path("config/policies.json")
DEFAULT_RAW = Path("data/raw/train.csv")

logging.basicConfig(level = logging.INFO, format = "%(asctime)s - %(levelname)s - %(message)s")

def load_schema(path_schema: Path) -> dict:

    if not path_schema.exists():
        raise FileNotFoundError(f"Schema not found: {path_schema}")
        
    try:
        with open(path_schema, "r") as f:
            schema = json.load(f)
    except json.JSONDecodeError as e:
        logging.error("Invalid schema")
        raise e
        
    return schema
    

def load_policies(path_policies: Path) -> dict:

    if not path_policies.exists():
        raise FileNotFoundError(f"Policies not found: {path_policies}")
        
    try:
        with open(path_policies, "r") as f:
            policy = json.load(f)
    except json.JSONDecodeError as e:
        logging.error("Invalid policy")
        raise e
        
    return policy
    
def load_raw_data(path_raw : Path) -> pd.DataFrame:
    return pd.read_csv(path_raw, low_memory = False)
    

def enforce_schema(df : pd.DataFrame, schema : dict) -> pd.DataFrame:
    
    expected_columns = schema["columns"]
    
    missing = [c for c in expected_columns if c not in df.columns]
    
    if missing:
        raise ValueError(f"Missing columns: {missing}")
        
    df = df[list(expected_columns.keys())].copy()
    
    for col, rules in expected_columns.items():
        expected_type = rules["type"]
        
        try:
            if expected_type == "datetime":
                df[col] = pd.to_datetime(df[col], errors = "raise")
            elif expected_type == "int":
                df[col] = df[col].astype("int64")
            elif expected_type == "float":
                df[col] = df[col].astype("float")
            elif expected_type == "category":
                df[col] = df[col].astype("category")
            elif expected_type == "str":
                df[col] = df[col].astype("str")
            else:
                raise ValueError(f"Data type not supported: {expected_type}")
        except Exception as e:
            raise TypeError(f"Error forcing column {col}: {e}")
            
    return df
        
        
def validate_ranges(df : pd.DataFrame, schema : dict) -> dict:
    violations = {}
    
    for col, rules in schema["columns"].items():
        if col not in df.columns:
            continue
    
        min_val = rules.get("min", None)
        max_val = rules.get("max", None)
      
        col_violations = {}
        if min_val is not None:
            if min_val == "today":
                min_val = datetime.utcnow()
          
            invalid_min = df[df[col] < min_val]
            if not invalid_min.empty:
                col_violations["below_min"] = int(len(invalid_min))
          
        if max_val is not None:
            if max_val == "today":
                max_val = datetime.utcnow()
            
            invalid_max = df[df[col] > max_val]
            if not invalid_max.empty:
                col_violations["above_max"] = int(len(invalid_max))
          
        if col_violations:
            violations[col] = col_violations
      
    return violations
    

def filter_invalid(df: pd.DataFrame, violations: dict, schema: dict, policies : dict) -> pd.DataFrame:
    
    policy = policies.get("invalid_policy", {})
    df = df.copy()
    
    for col, issues in violations.items():
        col_policy = policy.get(col, {})
        
        for issue_type, count in issues.items():
            action = col_policy.get(issue_type)
            
            if action is None:
                raise ValueError(f"There is not define policy for {col}:{issue_type}")
                
            if issue_type == "below_min":
                min_val = schema["columns"][col]["min"]
                
                if action == "drop":
                    df = df[df[col] >= min_val]
                    
                elif action == "cap":
                    df.loc[df[col] < min_val, col] = min_val
                    
            elif issue_type == "above_max":
                max_val = schema["columns"][col]["max"]
                if max_val == "today":
                    max_val = datetime.utcnow()
                    
                if action == "drop":
                    df = df[df[col] <= max_val]
                    
                elif action == "cap":
                    df.loc[df[col] > max_val, col] = max_val
                    
            else:
                raise ValueError(f"Violation type unknown: {issue_type}")
                
    return df


def handle_missing(df : pd.DataFrame, schema : dict) -> pd.DataFrame:
    
    for col, rules in schema["columns"].items():
    
        nullable = rules.get("nullable", True)
        impute_rule = rules.get("impute", None)
        
        n_missing = df[col].isna().sum()
        
        if not nullable and n_missing > 0:
            raise ValueError(f"Column {col} is not allowed to have null values")
            
    return 0
    
    
def save_intermediate(df):
    df.to_csv(DEFAULT_INTERMEDIATE, index = False)
    return 0
    
    
def main():
    df = load_raw_data(DEFAULT_RAW)
    schema = load_schema(DEFAULT_SCHEMA)
    policies = load_policies(DEFAULT_POLICY)
    
    df = enforce_schema(df, schema)
    handle_missing(df, schema)
    
    violations = validate_ranges(df, schema)
    if violations:
        df = filter_invalid(df, violations, shecma, policies)
        
    save_intermediate(df)
    
    
if __name__ == "__main__":
    main()
