# services/llm_explainer.py
import requests
from typing import Dict, Any
from config import OLLAMA_MODEL, OLLAMA_URL

def get_ai_explanation(health_data: Dict[str, Any], profile_data: Dict[str, Any], outliers: Dict[str, Any]) -> str:
    raw_filename = profile_data.get('filename', 'dataset.csv')
    filename = str(raw_filename).strip()
    if not filename or '\n' in filename or len(filename) > 100:
        filename = "dataset.csv"

    missing_cells = int(profile_data.get("missing_data", {}).get("total_missing_cells", 0))
    missing_by_col = profile_data.get("missing_data", {}).get("missing_by_column", {})
    duplicates = int(profile_data.get("duplicate_rows", 0))
    constants = profile_data.get("constant_columns", [])
    datatype_issues = profile_data.get("datatype_issues_detail", [])
    outlier_count = int(outliers.get("outlier_count", 0))
    outlier_cols = outliers.get("outlier_columns", {})

    numeric_cols = profile_data.get("numeric_features", [])
    categorical_cols = profile_data.get("categorical_features", [])
    all_columns = numeric_cols + categorical_cols
    columns_str = ", ".join(all_columns[:20]) if all_columns else "None"

    has_issues = (missing_cells > 0 or duplicates > 0 or len(constants) > 0 or outlier_count > 0 or len(datatype_issues) > 0)

    if not has_issues:
        prompt = f"""
You are an expert Data Scientist. The dataset '{filename}' has no major quality issues. Provide a concise explanation.
Columns: [{columns_str}]

Provide response in these structured sections:
### Dataset Domain
Briefly state what this dataset represents based on columns.

### Dataset Characteristics
Summarize key traits of the dataset.

### Potential Target Features
Highlight potential target candidates if any.
"""
    else:
        prompt = f"""
You are an expert Data Scientist. Analyze this dataset profile and provide a concise explanation of verified problems. Mention column names where relevant.
Filename: {filename}
Columns: [{columns_str}]
Missing cells: {missing_cells} across columns {list(missing_by_col.keys())}
Duplicate rows: {duplicates}
Constant columns: {constants}
Outlier values: {outlier_count} across columns {list(outlier_cols.keys())}
Datatype inconsistencies: {datatype_issues}

Provide response in these structured sections:
### Dataset Domain
Briefly state what this dataset represents based on columns.

### Detected Issues
- List specific verified problems with exact column names and counts.

### Why They Matter
Briefly explain the impact of these issues on modeling.

### Cleaning Summary
Summarize the cleaning actions applied.
"""

    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.2, "num_predict": 1000}
    }
    
    if not has_issues:
        default_explanation = f"""### Dataset Domain
The dataset '{filename}' appears to contain multi-attribute records suitable for analysis.

### Dataset Characteristics
The dataset is clean and well-structured across {len(all_columns)} features with no major quality defects.

### Potential Target Features
Suitable target columns can be determined based on task requirements.
"""
    else:
        default_explanation = f"""### Dataset Domain
The dataset '{filename}' contains multi-attribute records.

### Detected Issues
- Missing values: {missing_cells} cells affected across columns {list(missing_by_col.keys())}.
- Duplicate rows: {duplicates} full-row duplicates.
- Outlier values: {outlier_count} values outside IQR limits in columns {list(outlier_cols.keys())}.

### Why They Matter
Unaddressed quality issues can introduce training bias, skew distance metrics, and degrade estimator convergence.

### Cleaning Summary
Safe automated routines have resolved missing entries, removed duplicates, and treated extreme outliers.
"""

    try:
        res = requests.post(OLLAMA_URL, json=payload, timeout=20)
        if res.status_code == 200:
            text = res.json().get("response", "").strip()
            if text:
                return text
    except Exception:
        pass
    
    return default_explanation