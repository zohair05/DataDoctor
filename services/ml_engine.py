import os
import numpy as np
import pandas as pd
from typing import List, Dict, Any, Tuple
from config import (
    HIGH_CORRELATION_THRESHOLD,
    OUTLIER_Z_OR_IQR_THRESHOLD,
    MISSING_GOOD_MAX, MISSING_MODERATE_MAX, MISSING_POOR_MAX,
    DUPLICATE_GOOD_MAX, DUPLICATE_MODERATE_MAX, DUPLICATE_POOR_MAX,
    OUTLIER_GOOD_MAX, OUTLIER_MODERATE_MAX, OUTLIER_POOR_MAX,
    DATATYPE_GOOD_MAX, DATATYPE_MODERATE_MAX, DATATYPE_POOR_MAX,
    SPARSITY_GOOD_MAX, SPARSITY_MODERATE_MAX, SPARSITY_POOR_MAX,
    CONSTANT_GOOD_MAX, CONSTANT_MODERATE_MAX, CONSTANT_POOR_MAX,
    SEVERITY_ORDER
)
from services.dataset_profiler import generate_profile, load_dataframe

def detect_outliers(df: pd.DataFrame, numeric_columns: List[str]) -> Dict[str, Any]:
    """Single Source of Truth deterministic IQR outlier calculation using OUTLIER_Z_OR_IQR_THRESHOLD from config.py."""
    if not numeric_columns or len(df) < 5:
        return {
            "outlier_count": 0,
            "outlier_percentage": 0.0,
            "total_numeric_values": 0,
            "method_used": "IQR",
            "threshold": OUTLIER_Z_OR_IQR_THRESHOLD,
            "outlier_columns": {},
            "column_details": {},
            "excluded_columns": []
        }

    outlier_columns = {}
    column_details = {}
    excluded_columns = []
    total_outlier_count = 0
    total_numeric_values = 0

    for col in numeric_columns:
        series = df[col].dropna()
        if len(series) < 5:
            excluded_columns.append({"column": col, "reason": "Insufficient non-null observations"})
            continue
        if series.nunique() <= 1:
            excluded_columns.append({"column": col, "reason": "IQR is zero / no usable variation"})
            continue
            
        Q1 = float(series.quantile(0.25))
        Median = float(series.quantile(0.50))
        Q3 = float(series.quantile(0.75))
        IQR = Q3 - Q1
        
        if IQR == 0:
            excluded_columns.append({"column": col, "reason": "IQR is zero"})
            continue
            
        lower_bound = Q1 - OUTLIER_Z_OR_IQR_THRESHOLD * IQR
        upper_bound = Q3 + OUTLIER_Z_OR_IQR_THRESHOLD * IQR
        
        valid_mask = df[col].notna()
        col_values = df.loc[valid_mask, col].to_numpy()
        outliers_mask = (col_values < lower_bound) | (col_values > upper_bound)
        num_outliers = int(outliers_mask.sum())
        
        if num_outliers > 0:
            outlier_columns[str(col)] = num_outliers
            total_outlier_count += num_outliers
            
        column_details[str(col)] = {
            "outlier_count": num_outliers,
            "q1": round(Q1, 4),
            "median": round(Median, 4),
            "q3": round(Q3, 4),
            "iqr": round(IQR, 4),
            "lower_bound": round(lower_bound, 4),
            "upper_bound": round(upper_bound, 4)
        }
        total_numeric_values += len(col_values)

    outlier_percentage = round((float(total_outlier_count) / float(total_numeric_values)) * 100.0, 2) if total_numeric_values > 0 else 0.0

    return {
        "outlier_count": total_outlier_count,
        "outlier_percentage": outlier_percentage,
        "total_numeric_values": total_numeric_values,
        "method_used": "IQR",
        "threshold": OUTLIER_Z_OR_IQR_THRESHOLD,
        "outlier_columns": outlier_columns,
        "column_details": column_details,
        "excluded_columns": excluded_columns
    }

def evaluate_classification_suitability(profile: Dict[str, Any]) -> Tuple[float, List[str]]:
    checklist = []
    score = 80.0
    has_categorical = len(profile.get("categorical_features", [])) > 0
    total_rows = profile.get("total_rows", 0)
    missing_cells = profile.get("missing_data", {}).get("total_missing_cells", 0)

    if has_categorical:
        checklist.append("✔ categorical target-like feature available")
    else:
        score -= 30.0
        checklist.append("✘ lack of discrete categorical labels")

    if total_rows >= 50:
        checklist.append("✔ sufficient rows available for training")
    else:
        score -= 25.0
        checklist.append("✘ low sample size (< 50 rows)")

    if missing_cells == 0:
        checklist.append("✔ zero missing values")
    else:
        score -= 10.0
        checklist.append("⚠ missing values present")

    return max(10.0, min(100.0, score)), checklist

def evaluate_regression_suitability(profile: Dict[str, Any]) -> Tuple[float, List[str]]:
    checklist = []
    score = 85.0
    numeric_cols = profile.get("numeric_features", [])
    total_rows = profile.get("total_rows", 0)

    if len(numeric_cols) >= 2:
        checklist.append("✔ continuous numeric features available")
    else:
        score -= 35.0
        checklist.append("✘ insufficient numeric columns for mapping")

    if total_rows >= 30:
        checklist.append("✔ adequate sample size for numerical fitting")
    else:
        score -= 25.0
        checklist.append("✘ small sample size for regression")

    return max(10.0, min(100.0, score)), checklist

def evaluate_clustering_suitability(profile: Dict[str, Any], outlier_pct: float) -> Tuple[float, List[str]]:
    checklist = []
    score = 85.0
    numeric_cols = profile.get("numeric_features", [])
    duplicates = profile.get("duplicate_rows", 0)

    if len(numeric_cols) >= 2:
        checklist.append("✔ multiple numeric features available for distance metrics")
    else:
        score -= 35.0
        checklist.append("✘ few numeric columns for distance calculation")

    if duplicates == 0:
        checklist.append("✔ no duplicate rows distorting density")
    else:
        score -= 10.0
        checklist.append("⚠ duplicate rows present affecting clusters")

    if outlier_pct < 5.0:
        checklist.append("✔ low outlier contamination")
    else:
        score -= 15.0
        checklist.append("⚠ outlier contamination may affect centroid calculations")

    return max(10.0, min(100.0, score)), checklist

def _get_status(val_pct: float, good_max: float, mod_max: float, poor_max: float) -> str:
    if val_pct <= good_max:
        return "Excellent" if val_pct == 0.0 else "Good"
    elif val_pct <= mod_max:
        return "Moderate"
    elif val_pct <= poor_max:
        return "Poor"
    else:
        return "Critical"

def build_dataset_quality_report(profile: Dict[str, Any], outliers: Dict[str, Any]) -> Dict[str, Any]:
    total_rows = int(profile.get("total_rows", 0))
    total_columns = int(profile.get("total_columns", 0))
    total_cells = total_rows * total_columns

    if total_cells == 0:
        raise ValueError("Dataset contains no data.")
    if total_rows == 0:
        raise ValueError("Dataset contains no rows.")

    missing_cells = int(profile.get("missing_data", {}).get("total_missing_cells", 0))
    duplicate_rows = int(profile.get("duplicate_rows", 0))
    constant_columns = profile.get("constant_columns", [])
    datatype_inconsistencies = int(profile.get("datatype_inconsistencies", 0))
    sparsity_issues = int(profile.get("sparsity_issues", 0))

    missing_pct = (float(missing_cells) / float(total_cells)) * 100.0 if total_cells > 0 else 0.0
    missing_status = _get_status(missing_pct, MISSING_GOOD_MAX, MISSING_MODERATE_MAX, MISSING_POOR_MAX)
    missing_val_str = f"{missing_pct:.2f}%"

    duplicate_pct = (float(duplicate_rows) / float(total_rows)) * 100.0 if total_rows > 0 else 0.0
    duplicate_status = _get_status(duplicate_pct, DUPLICATE_GOOD_MAX, DUPLICATE_MODERATE_MAX, DUPLICATE_POOR_MAX)
    duplicate_val_str = f"{duplicate_pct:.2f}%"

    outlier_percentage = float(outliers.get("outlier_percentage", 0.0))
    outlier_status = _get_status(outlier_percentage, OUTLIER_GOOD_MAX, OUTLIER_MODERATE_MAX, OUTLIER_POOR_MAX)
    outlier_val_str = f"{outlier_percentage:.2f}% evaluated numeric values"

    categorical_column_count = len(profile.get("categorical_features", []))
    datatype_pct = (float(datatype_inconsistencies) / float(categorical_column_count) * 100.0) if categorical_column_count > 0 else 0.0
    datatype_status = _get_status(datatype_pct, DATATYPE_GOOD_MAX, DATATYPE_MODERATE_MAX, DATATYPE_POOR_MAX)
    datatype_val_str = f"{datatype_pct:.2f}% affected columns"

    numeric_column_count = len(profile.get("numeric_features", []))
    sparsity_pct = (float(sparsity_issues) / float(numeric_column_count) * 100.0) if numeric_column_count > 0 else 0.0
    sparsity_status = _get_status(sparsity_pct, SPARSITY_GOOD_MAX, SPARSITY_MODERATE_MAX, SPARSITY_POOR_MAX)
    sparsity_val_str = f"{sparsity_pct:.2f}%"

    const_count = len(constant_columns) if constant_columns else 0
    constant_pct = (float(const_count) / float(total_columns) * 100.0) if total_columns > 0 else 0.0
    constant_status = _get_status(constant_pct, CONSTANT_GOOD_MAX, CONSTANT_MODERATE_MAX, CONSTANT_POOR_MAX)
    constant_val_str = f"{constant_pct:.2f}%"

    quality_matrix = [
        {"dimension": "Missing Values", "measured_value": missing_val_str, "status": missing_status},
        {"dimension": "Duplicate Rows", "measured_value": duplicate_val_str, "status": duplicate_status},
        {"dimension": "Outliers", "measured_value": outlier_val_str, "status": outlier_status},
        {"dimension": "Datatype Consistency", "measured_value": datatype_val_str, "status": datatype_status},
        {"dimension": "High Sparsity", "measured_value": sparsity_val_str, "status": sparsity_status},
        {"dimension": "Constant Columns", "measured_value": constant_val_str, "status": constant_status}
    ]

    class_score, class_checklist = evaluate_classification_suitability(profile)
    reg_score, reg_checklist = evaluate_regression_suitability(profile)
    clust_score, clust_checklist = evaluate_clustering_suitability(profile, outlier_percentage)

    task_readiness = {
        "Classification": {"percentage": class_score, "checklist": class_checklist},
        "Regression": {"percentage": reg_score, "checklist": reg_checklist},
        "Clustering": {"percentage": clust_score, "checklist": clust_checklist}
    }

    return {
        "quality_matrix": quality_matrix,
        "task_readiness": task_readiness
    }

generate_dataset_quality_assessment = build_dataset_quality_report

def execute_cleaning_pipeline(filepath: str) -> Tuple[str, Dict[str, Any], Dict[str, Any]]:
    orig_df = load_dataframe(filepath)
    df = orig_df.copy()

    # Profile the original data so datatype issues can also trigger cleaning.
    orig_profile = generate_profile(orig_df)

    datatype_issue_details = orig_profile.get("datatype_issues_detail", [])
    datatype_issue_map = {
        str(item.get("column")): str(item.get("issue", "")).lower()
        for item in datatype_issue_details
        if item.get("column") is not None
    }
    has_datatype_issues = len(datatype_issue_map) > 0

    has_duplicates = df.duplicated().sum() > 0
    has_missing = df.isnull().sum().sum() > 0
    has_constants = any(df[c].nunique(dropna=False) <= 1 for c in df.columns)

    num_cols = list(df.select_dtypes(include='number').columns)
    orig_outliers_res = detect_outliers(df, num_cols)
    has_outliers = orig_outliers_res["outlier_count"] > 0

    # Datatype inconsistency must also trigger the cleaning pipeline.
    if not (
        has_duplicates
        or has_missing
        or has_constants
        or has_outliers
        or has_datatype_issues
    ):
        return filepath, orig_profile, None

    df = df.drop_duplicates()
    const_cols = [c for c in df.columns if df[c].nunique(dropna=False) <= 1]
    df = df.drop(columns=const_cols, errors='ignore')

    # ---------------------------------------------------------
    # DATATYPE CONSISTENCY CLEANING
    #
    # Only columns actually flagged by the profiler are changed.
    # This is dataset-independent and does not hard-code column
    # names or assumptions about a particular dataset.
    # ---------------------------------------------------------
    placeholder_tokens = {
        "n/a", "na", "null", "none", "unknown",
        "missing", "-", "?", "undefined", ""
    }

    for c, issue in datatype_issue_map.items():
        if c not in df.columns:
            continue

        series = df[c]

        if not (
            pd.api.types.is_object_dtype(series)
            or pd.api.types.is_string_dtype(series)
        ):
            continue

        # 1. Normalize whitespace for every flagged text column.
        cleaned = series.astype("string").str.strip()

        # 2. Convert textual missing-value markers to real NaN.
        cleaned_lower = cleaned.str.lower()
        cleaned = cleaned.mask(cleaned_lower.isin(placeholder_tokens))

        # 3. If the same value appears with different capitalization,
        #    choose the most frequent spelling as the canonical value.
        #    This is safe and dataset-independent because it only changes
        #    values where case-insensitive duplicates actually exist.
        non_null_values = cleaned.dropna().astype(str)

        if not non_null_values.empty:
            grouped = (
                pd.DataFrame({
                    "original": non_null_values,
                    "key": non_null_values.str.casefold()
                })
                .groupby("key")["original"]
            )

            canonical_map = grouped.agg(
                lambda values: values.value_counts().idxmax()
            ).to_dict()

            has_case_variants = any(
                len(set(values)) > 1
                for values in grouped.apply(list)
            )

            if has_case_variants:
                cleaned = cleaned.map(
                    lambda value: (
                        canonical_map.get(str(value).casefold(), value)
                        if pd.notna(value) else value
                    )
                )

        # 4. For genuinely mixed types, convert to numeric only when
        #    there is strong evidence that the whole column is numeric.
        if "mixed" in issue and "type" in issue:
            non_null = cleaned.dropna()

            if not non_null.empty:
                numeric_candidate = pd.to_numeric(
                    non_null,
                    errors="coerce"
                )
                numeric_ratio = numeric_candidate.notna().mean()

                if numeric_ratio >= 0.95:
                    cleaned_numeric = pd.to_numeric(
                        cleaned,
                        errors="coerce"
                    )

                    if (
                        cleaned_numeric.notna().all()
                        and (cleaned_numeric % 1 == 0).all()
                    ):
                        df[c] = cleaned_numeric.astype("Int64")
                    else:
                        df[c] = cleaned_numeric

                    continue

        # Keep genuinely categorical/text columns as text.
        df[c] = cleaned.astype("string")

    # Existing missing-value cleaning remains unchanged.
    cat_cols = df.select_dtypes(exclude='number').columns
    if len(num_cols) > 0:
        existing_num = [c for c in num_cols if c in df.columns]
        if existing_num:
            df[existing_num] = df[existing_num].fillna(df[existing_num].median())
    for c in cat_cols:
        mode_val = df[c].mode(dropna=True)
        fill_v = mode_val.iloc[0] if not mode_val.empty else "Missing"
        df[c] = df[c].fillna(fill_v)

    cleaned_num_cols = list(df.select_dtypes(include='number').columns)
    cleaning_outlier_res = detect_outliers(df, cleaned_num_cols)
    column_details = cleaning_outlier_res.get("column_details", {})

    for col, details in column_details.items():
        if details["outlier_count"] > 0 and col in df.columns:
            lower = details["lower_bound"]
            upper = details["upper_bound"]
            df[col] = df[col].clip(lower=lower, upper=upper)

    cleaned_filename = f"cleaned_{os.path.basename(filepath)}"
    cleaned_filepath = os.path.join(os.path.dirname(filepath), cleaned_filename)
    df.to_csv(cleaned_filepath, index=False)

    new_profile = generate_profile(df)
    new_outliers = detect_outliers(df, new_profile["numeric_features"])

    orig_qa = build_dataset_quality_report(orig_profile, orig_outliers_res)
    clean_qa = build_dataset_quality_report(new_profile, new_outliers)

    def get_matrix_val(matrix, dim):
        for item in matrix:
            if item["dimension"] == dim:
                return item["measured_value"]
        return "0%"

    orig_q_matrix = orig_qa["quality_matrix"]
    clean_q_matrix = clean_qa["quality_matrix"]

    comparison_metrics = {
        "original_rows": len(orig_df),
        "cleaned_rows": len(df),
        "original_cols": len(orig_df.columns),
        "cleaned_cols": len(df.columns),
        "original_missing": int(orig_df.isnull().sum().sum()),
        "cleaned_missing": int(df.isnull().sum().sum()),
        "original_duplicates": int(orig_df.duplicated().sum()),
        "cleaned_duplicates": int(df.duplicated().sum()),
        "original_outliers": orig_outliers_res.get("outlier_count", 0),
        "cleaned_outliers": new_outliers.get("outlier_count", 0),
        "original_datatype": get_matrix_val(orig_q_matrix, "Datatype Consistency"),
        "cleaned_datatype": get_matrix_val(clean_q_matrix, "Datatype Consistency"),
        "original_sparsity": get_matrix_val(orig_q_matrix, "High Sparsity"),
        "cleaned_sparsity": get_matrix_val(clean_q_matrix, "High Sparsity"),
        "original_constant": get_matrix_val(orig_q_matrix, "Constant Columns"),
        "cleaned_constant": get_matrix_val(clean_q_matrix, "Constant Columns")
    }

    return cleaned_filepath, new_profile, comparison_metrics


def calculate_correlations(df: pd.DataFrame, numeric_columns: List[str]) -> Dict[str, Any]:
    if not numeric_columns or len(numeric_columns) < 2:
        return {"highly_correlated_pairs": [], "all_pairs": [], "matrix": None}

    sub_df = df[numeric_columns].select_dtypes(include=[np.number])
    if sub_df.shape[1] < 2:
        return {"highly_correlated_pairs": [], "all_pairs": [], "matrix": None}

    corr_df = sub_df.corr().replace([np.inf, -np.inf], np.nan).fillna(0.0).round(2)
    clean_values = np.nan_to_num(corr_df.values, nan=0.0, posinf=0.0, neginf=0.0).tolist()

    matrix_data = {
        "columns": [str(c) for c in corr_df.columns],
        "values": clean_values
    }

    cols = list(corr_df.columns)
    high_corr = []
    all_pairs = []
    
    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            val = float(corr_df.iloc[i, j])
            abs_val = abs(val)
            
            if abs_val >= 0.85:
                strength = "Very Strong"
            elif abs_val >= 0.70:
                strength = "Strong"
            elif abs_val >= 0.50:
                strength = "Moderate"
            elif abs_val >= 0.30:
                strength = "Weak"
            else:
                strength = "Very Weak"
                
            pair_obj = {
                "feature_1": str(cols[i]),
                "feature_2": str(cols[j]),
                "correlation": val,
                "strength": strength
            }
            
            all_pairs.append(pair_obj)
            if abs_val > float(HIGH_CORRELATION_THRESHOLD):
                high_corr.append(pair_obj)

    high_corr = sorted(high_corr, key=lambda x: abs(float(x["correlation"])), reverse=True)
    all_pairs = sorted(all_pairs, key=lambda x: abs(float(x["correlation"])), reverse=True)

    return {
        "highly_correlated_pairs": high_corr,
        "all_pairs": all_pairs,
        "matrix": matrix_data
    }