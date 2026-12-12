import os
import math
import re
import pandas as pd
import numpy as np
from typing import Dict, Any
from config import CLASS_IMBALANCE_THRESHOLD

def load_dataframe(filepath: str) -> pd.DataFrame:
    _, ext = os.path.splitext(filepath.lower())
    if ext == '.csv':
        try:
            return pd.read_csv(filepath, encoding='utf-8')
        except UnicodeDecodeError:
            try:
                return pd.read_csv(filepath, encoding='latin1')
            except UnicodeDecodeError:
                return pd.read_csv(filepath, encoding='utf-16')
    elif ext in ['.xlsx', '.xls']:
        return pd.read_excel(filepath)
    else:
        raise ValueError("Unsupported file format.")

def generate_profile(df: pd.DataFrame) -> Dict[str, Any]:
    df = df.copy()
    placeholder_list = ["NA", "N/A", "?", "-", "--", "NULL", "null", "None", "undefined", "n/a", ""]
    df.replace(placeholder_list, np.nan, inplace=True)

    total_rows = int(len(df))
    total_columns = int(len(df.columns))
    
    memory_mb = round(float(df.memory_usage(deep=True).sum() / (1024 * 1024)), 2)
    duplicate_rows = int(df.duplicated().sum())
    total_missing = int(df.isnull().sum().sum())
    
    numeric_features = [str(c) for c in df.select_dtypes(include=['number']).columns]
    categorical_features = [str(c) for c in df.select_dtypes(exclude=['number']).columns]

    data_preview = df.head(10).fillna("").to_dict(orient="records")
    
    descriptive_stats = {}
    for col in numeric_features:
        desc = df[col].describe()
        descriptive_stats[col] = {
            "count": int(desc.get("count", 0)),
            "mean": round(float(desc.get("mean", 0.0)), 2),
            "std": round(float(desc.get("std", 0.0)), 2),
            "min": float(desc.get("min", 0.0)),
            "25%": float(desc.get("25%", 0.0)),
            "50%": float(desc.get("50%", 0.0)),
            "75%": float(desc.get("75%", 0.0)),
            "max": float(desc.get("max", 0.0))
        }

    categorical_stats = {}
    for col in categorical_features:
        mode_series = df[col].mode(dropna=True)
        top_val = str(mode_series.iloc[0]) if not mode_series.empty else "N/A"
        top_freq = int(df[col].value_counts().iloc[0]) if not df[col].value_counts().empty else 0
        categorical_stats[col] = {
            "unique_values": int(df[col].nunique(dropna=True)),
            "most_frequent": top_val,
            "frequency": top_freq
        }

    column_cardinality = {}
    identifier_columns = []
    high_cardinality_columns = []

    for col in df.columns:
        col_str = str(col)
        unique_count = int(df[col].nunique(dropna=True))
        cardinality_ratio = round(unique_count / total_rows, 4) if total_rows > 0 else 0.0
        
        column_cardinality[col_str] = {
            "unique_values": unique_count,
            "cardinality_ratio": cardinality_ratio
        }

        lower_name = col_str.lower()
        if (
            cardinality_ratio > 0.95
            and total_rows > 10
            and any(k in lower_name for k in ["id", "uuid", "key", "code", "number", "identifier"])
        ):
            identifier_columns.append(col_str)
        elif col_str in categorical_features and cardinality_ratio > 0.5 and unique_count > 20:
            high_cardinality_columns.append(col_str)

    constant_columns = [str(col) for col in df.columns if int(df[col].nunique(dropna=False)) <= 1]

    # Explicit Date/Time Column Detection with format="mixed" to avoid inference warnings
    datetime_columns = []
    for col in df.columns:
        if col in numeric_features:
            continue
        series = df[col].dropna()
        if len(series) < 5:
            continue
        try:
            parsed = pd.to_datetime(series, errors='coerce', format='mixed')
            valid_ratio = parsed.notna().mean()
            if valid_ratio >= 0.8:
                has_time = any(p.hour != 0 or p.minute != 0 or p.second != 0 for p in parsed.dropna())
                col_type = "Datetime" if has_time else "Date"
                min_val = str(parsed.min())
                max_val = str(parsed.max())
                valid_count = int(parsed.notna().sum())
                missing_count = int(df[col].isna().sum())
                datetime_columns.append({
                    "column": str(col),
                    "type": col_type,
                    "min": min_val,
                    "max": max_val,
                    "valid_count": valid_count,
                    "missing_count": missing_count
                })
        except Exception:
            pass

    missing_by_column = df.isnull().sum()
    missing_cols_dict = {str(k): int(v) for k, v in missing_by_column[missing_by_column > 0].to_dict().items()}

    datatype_inconsistencies = 0
    datatype_issues_detail = []
    sparsity_issues = 0
    placeholder_tokens = {'n/a', 'na', 'null', 'none', 'unknown', 'missing', '-', '?', 'undefined'}

    for col in df.columns:
        series = df[col]
        col_str = str(col)
        
        if pd.api.types.is_numeric_dtype(series) and total_rows > 0:
            zero_count = sum(1 for x in series.tolist() if x == 0 or (pd.notna(x) and float(x) == 0.0))
            if (zero_count / total_rows) > 0.8:
                sparsity_issues += 1

        is_inconsistent = False
        issue_reason = ""

        # Datatype consistency is based on the actual stored datatype,
        # not on whether categorical values happen to look numeric.
        # Numeric-looking strings can be valid IDs, ZIP/PIN codes,
        # product codes, floor labels, room numbers, etc.
        if col_str not in [d["column"] for d in datetime_columns]:
            non_null_vals = series.dropna().tolist()

            if len(non_null_vals) > 0:

                # Detect genuinely mixed Python value types.
                unique_type_names = {
                    type(value).__name__
                    for value in non_null_vals
                }

                if len(unique_type_names) > 1:
                    is_inconsistent = True
                    issue_reason = "mixed data types"

                # For text columns, detect representation inconsistencies
                # that can be safely identified without assuming semantics.
                elif pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series):

                    # Example: "Ahmedabad", " Mumbai", "Delhi "
                    has_whitespace_issue = any(
                        isinstance(value, str) and value != value.strip()
                        for value in non_null_vals
                    )

                    if has_whitespace_issue:
                        is_inconsistent = True
                        issue_reason = "inconsistent whitespace"

                    else:
                        # Example: "Male", "male", "MALE"
                        original_values = [
                            value.strip()
                            for value in non_null_vals
                            if isinstance(value, str)
                        ]
                        normalized_values = [
                            value.strip().lower()
                            for value in non_null_vals
                            if isinstance(value, str)
                        ]

                        if (
                            len(original_values) == len(non_null_vals)
                            and len(set(original_values)) > len(set(normalized_values))
                        ):
                            is_inconsistent = True
                            issue_reason = "inconsistent capitalization"
        if is_inconsistent:
            datatype_inconsistencies += 1
            datatype_issues_detail.append({"column": col_str, "issue": issue_reason})

    email_regex = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
    phone_regex = re.compile(r"\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b")
    ssn_regex = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
    credit_regex = re.compile(r"\b(?:\d[ -]*?){13,16}\b")

    detected_pii = []
    for col in df.columns:
        col_str = str(col)
        sample_vals = [str(val) for val in df[col].dropna().tolist()]
        if not sample_vals:
            continue
            
        email_matches = sum(1 for v in sample_vals if email_regex.search(v))
        phone_matches = sum(1 for v in sample_vals if phone_regex.search(v))
        ssn_matches = sum(1 for v in sample_vals if ssn_regex.search(v))
        credit_matches = sum(1 for v in sample_vals if credit_regex.search(v))
        
        total_non_null = len(sample_vals)
        pii_type = None
        match_count = 0
        
        if email_matches > 0 and (email_matches / total_non_null >= 0.01 or email_matches >= 3):
            pii_type = "Email address"
            match_count = email_matches
        elif phone_matches > 0 and (phone_matches / total_non_null >= 0.01 or phone_matches >= 3):
            pii_type = "Phone number"
            match_count = phone_matches
        elif ssn_matches > 0:
            pii_type = "SSN pattern"
            match_count = ssn_matches
        elif credit_matches > 0:
            pii_type = "Credit card pattern"
            match_count = credit_matches

        if pii_type and match_count > 0:
            match_pct = round((match_count / total_non_null) * 100.0, 2)
            detected_pii.append({
                "column": col_str,
                "type": pii_type,
                "matched_count": match_count,
                "match_percentage": match_pct
            })

    class_imbalance = []
    for col in categorical_features:
        if int(df[col].nunique(dropna=True)) > 1 and int(df[col].nunique(dropna=True)) <= 20:
            counts = df[col].value_counts(normalize=True)
            if not counts.empty:
                top_freq = float(counts.iloc[0])
                top_val = str(counts.index[0])
                if top_freq > CLASS_IMBALANCE_THRESHOLD:
                    class_imbalance.append({
                        "column": str(col), 
                        "classes": int(df[col].nunique(dropna=True)),
                        "dominant_class": top_val,
                        "frequency": round(top_freq * 100.0, 1)
                    })

    float64_cols = list(df.select_dtypes(include=['float64']).columns)
    int64_cols = list(df.select_dtypes(include=['int64']).columns)
    optimizable_count = len(float64_cols) + len(int64_cols)
    potential_savings = round(memory_mb * 0.35, 2) if optimizable_count > 0 else 0.0

    memory_advisor = {
        "current_memory": memory_mb,
        "optimizable_columns": optimizable_count,
        "estimated_savings_mb": potential_savings,
        "recommendation": f"Downcast suitable numeric columns where doing so does not materially change the data representation."
    }

    target_candidates = []
    for col in df.columns:
        col_str = str(col)
        lower_name = col_str.lower()
        if col_str in identifier_columns or col_str in constant_columns:
            continue
        unique_cnt = int(df[col].nunique(dropna=True))
        card_ratio = unique_cnt / total_rows if total_rows > 0 else 0
        
        is_target_name = any(k in lower_name for k in ['target', 'label', 'class', 'price', 'rent', 'salary', 'cost', 'sales', 'score', 'outcome', 'output', 'status', 'category'])
        
        if col_str in numeric_features and unique_cnt > 10 and not is_target_name and card_ratio > 0.9:
            continue
            
        if col_str in numeric_features and unique_cnt > 5:
            target_candidates.append({
                "column": col_str,
                "type": "regression",
                "reason": "Numeric variable with sufficient variance, suitable for regression modeling."
            })
        elif col_str in categorical_features and 2 <= unique_cnt <= 15:
            target_candidates.append({
                "column": col_str,
                "type": "classification",
                "reason": "Categorical variable with discrete classes, suitable for classification modeling."
            })

    # Improved Calibrated Target Leakage Detector
    target_leakage = []
    explicit_high_keywords = ['claim_paid', 'final_result', 'discharge_status', 'settlement', 'resolution']
    potential_medium_keywords = ['status', 'result', 'outcome', 'post_status']

    for col in df.columns:
        col_str = str(col)
        lower_name = col_str.lower()
        if any(kw in lower_name for kw in explicit_high_keywords):
            target_leakage.append({
                "column": col_str,
                "risk": "High",
                "reason": "Explicit post-outcome keyword strongly suggests target leakage."
            })
        elif any(kw in lower_name for kw in potential_medium_keywords):
            target_leakage.append({
                "column": col_str,
                "risk": "Potential / Medium",
                "reason": "Column name suggests possible post-outcome information; inspect if generated after prediction time."
            })

    profile = {
        "filename": str(getattr(df, 'name', 'dataset.csv')),
        "total_rows": total_rows,
        "total_columns": total_columns,
        "numeric_column_count": len(numeric_features),
        "categorical_column_count": len(categorical_features),
        "column_cardinality": column_cardinality,
        "identifier_columns": identifier_columns,
        "high_cardinality_columns": high_cardinality_columns,
        "memory_usage_mb": memory_mb,
        "duplicate_rows": duplicate_rows,
        "numeric_features": numeric_features,
        "categorical_features": categorical_features,
        "constant_columns": constant_columns,
        "datetime_columns": datetime_columns,
        "pii_columns": detected_pii,
        "class_imbalance": class_imbalance,
        "datatype_inconsistencies": datatype_inconsistencies,
        "datatype_issues_detail": datatype_issues_detail,
        "sparsity_issues": sparsity_issues,
        "memory_advisor": memory_advisor,
        "data_preview": data_preview,
        "descriptive_stats": descriptive_stats,
        "categorical_stats": categorical_stats,
        "target_candidates": target_candidates[:3],
        "target_leakage": target_leakage,
        "missing_data": {
            "total_missing_cells": total_missing,
            "missing_by_column": missing_cols_dict
        }
    }
    return profile