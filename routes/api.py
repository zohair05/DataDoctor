# routes/api.py
import uuid
import math
import numpy as np
import pandas as pd
from typing import List, Any
from pathlib import Path

from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import get_db, DatasetRecord
from config import UPLOAD_DIR
from services.dataset_profiler import load_dataframe, generate_profile
from services.ml_engine import generate_dataset_quality_assessment, detect_outliers, calculate_correlations, execute_cleaning_pipeline
from services.llm_explainer import get_ai_explanation

router = APIRouter()

ALLOWED_EXTENSIONS = (".csv", ".xlsx", ".xls")
MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB

def sanitize_json_data(obj: Any) -> Any:
    if obj is None:
        return 0
    if isinstance(obj, float):
        return 0.0 if (math.isnan(obj) or math.isinf(obj)) else obj
    if isinstance(obj, (int, str, bool)):
        return obj
    if isinstance(obj, dict):
        return {str(k): sanitize_json_data(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [sanitize_json_data(v) for v in obj]
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.floating):
        val = float(obj)
        return 0.0 if (math.isnan(val) or math.isinf(val)) else val
    if isinstance(obj, np.ndarray):
        return sanitize_json_data(obj.tolist())
    if isinstance(obj, pd.Series):
        return sanitize_json_data(obj.tolist())
    if isinstance(obj, pd.DataFrame):
        return sanitize_json_data(obj.to_dict(orient="records"))
    try:
        if pd.isna(obj):
            return 0
    except Exception:
        pass
    return str(obj)

class CompareRequest(BaseModel):
    dataset_ids: List[int]

@router.post("/upload")
async def upload_datasets(files: List[UploadFile] = File(...), db: Session = Depends(get_db)):
    if not files:
        raise HTTPException(status_code=400, detail="No files selected.")
    saved_datasets = []
    for file in files:
        if not file.filename.lower().endswith(ALLOWED_EXTENSIONS):
            raise HTTPException(status_code=400, detail=f"Only CSV/Excel supported. Skipped {file.filename}")
        contents = await file.read()
        if len(contents) > MAX_FILE_SIZE:
            raise HTTPException(status_code=400, detail=f"File {file.filename} is too large (>20MB).")
        unique_name = f"{uuid.uuid4().hex[:8]}_{file.filename}"
        filepath = UPLOAD_DIR / unique_name
        with open(filepath, "wb") as buffer:
            buffer.write(contents)
        record = DatasetRecord(filename=file.filename, filepath=str(filepath))
        db.add(record)
        db.commit()
        db.refresh(record)
        saved_datasets.append({"dataset_id": record.id, "filename": record.filename})
    return {"message": "Files uploaded successfully.", "datasets": saved_datasets}

@router.get("/analyze/{dataset_id}")
async def analyze_dataset(dataset_id: int, db: Session = Depends(get_db)):
    record = db.query(DatasetRecord).filter(DatasetRecord.id == dataset_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Dataset not found.")

    try:
        df = load_dataframe(record.filepath)
        if df.empty:
            raise HTTPException(status_code=400, detail="Uploaded dataset is empty.")

        profile = generate_profile(df)
        outliers = detect_outliers(df, profile["numeric_features"])
        correlations = calculate_correlations(df, profile["numeric_features"])
        quality_assessment = generate_dataset_quality_assessment(profile, outliers)
        
        cleaned_filepath, cleaned_profile, comparison_metrics = execute_cleaning_pipeline(record.filepath)
        
        cleaned_qa = None
        if comparison_metrics:
            cleaned_outliers = detect_outliers(load_dataframe(cleaned_filepath), cleaned_profile["numeric_features"])
            cleaned_qa = generate_dataset_quality_assessment(cleaned_profile, cleaned_outliers)

        explanation = get_ai_explanation(quality_assessment, profile, outliers)

        record.status = "ANALYZED"
        db.commit()

        response_payload = {
            "dataset_id": dataset_id,
            "filename": record.filename,
            "profile": profile,
            "outliers": outliers,
            "correlations": correlations,
            "quality_assessment": quality_assessment,
            "cleaning_comparison": {
                "metrics": comparison_metrics,
                "cleaned_quality_matrix": cleaned_qa["quality_matrix"] if cleaned_qa else None,
                "download_url": f"/api/download-cleaned/{dataset_id}" if comparison_metrics else None
            },
            "ai_explanation": explanation
        }

        return sanitize_json_data(response_payload)

    except HTTPException as he:
        raise he
    except Exception as error:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(error)}")

@router.get("/download-cleaned/{dataset_id}")
async def download_cleaned_dataset(dataset_id: int, db: Session = Depends(get_db)):
    record = db.query(DatasetRecord).filter(DatasetRecord.id == dataset_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    
    cleaned_filepath = Path(record.filepath).parent / f"cleaned_{Path(record.filepath).name}"
    if not cleaned_filepath.exists():
        cleaned_filepath, _, metrics = execute_cleaning_pipeline(record.filepath)
        if not metrics:
            raise HTTPException(status_code=400, detail="No cleaning was necessary for this dataset.")
        
    return FileResponse(path=str(cleaned_filepath), filename=f"cleaned_{record.filename}", media_type='text/csv')

@router.post("/compare")
async def compare_datasets(request: CompareRequest, db: Session = Depends(get_db)):
    if len(request.dataset_ids) < 2:
        raise HTTPException(status_code=400, detail="Need at least 2 datasets to compare.")
    
    comparison_results = []
    winner_data = None
    min_issues = 9999
    processed_count = 0

    for d_id in request.dataset_ids:
        record = db.query(DatasetRecord).filter(DatasetRecord.id == d_id).first()
        if not record:
            comparison_results.append({
                "dataset_id": d_id,
                "filename": "unknown",
                "error": "Dataset record not found in database."
            })
            continue
            
        try:
            df = load_dataframe(record.filepath)
            if df.empty:
                comparison_results.append({
                    "dataset_id": d_id,
                    "filename": record.filename,
                    "error": "Uploaded dataset is empty."
                })
                continue

            profile = generate_profile(df)
            outliers = detect_outliers(df, profile["numeric_features"])
            correlations = calculate_correlations(df, profile["numeric_features"])
            qa = generate_dataset_quality_assessment(profile, outliers)
            
            q_matrix = qa.get("quality_matrix", [])
            critical_count = sum(1 for item in q_matrix if item.get("status") == "Critical")
            poor_count = sum(1 for item in q_matrix if item.get("status") == "Poor")
            moderate_count = sum(1 for item in q_matrix if item.get("status") == "Moderate")
            good_count = sum(1 for item in q_matrix if item.get("status") == "Good")
            excellent_count = sum(1 for item in q_matrix if item.get("status") == "Excellent")

            missing_val_str = next((item["measured_value"] for item in q_matrix if item["dimension"] == "Missing Values"), "0%")
            duplicate_val_str = next((item["measured_value"] for item in q_matrix if item["dimension"] == "Duplicate Rows"), "0%")
            outlier_val_str = next((item["measured_value"] for item in q_matrix if item["dimension"] == "Outliers"), "0%")
            datatype_val_str = next((item["measured_value"] for item in q_matrix if item["dimension"] == "Datatype Consistency"), "0%")
            sparsity_val_str = next((item["measured_value"] for item in q_matrix if item["dimension"] == "High Sparsity"), "0%")
            constant_val_str = next((item["measured_value"] for item in q_matrix if item["dimension"] == "Constant Columns"), "0%")

            cleaned_filepath, cleaned_profile, comparison_metrics = execute_cleaning_pipeline(record.filepath)

            total_issues = critical_count + poor_count + moderate_count

            comparison_results.append({
                "dataset_id": d_id,
                "filename": record.filename,
                "rows": profile["total_rows"],
                "cols": profile["total_columns"],
                "missing_cells_metric": missing_val_str,
                "duplicate_rows_metric": duplicate_val_str,
                "outliers_metric": outlier_val_str,
                "datatype_metric": datatype_val_str,
                "sparsity_metric": sparsity_val_str,
                "constant_metric": constant_val_str,
                "critical_count": critical_count,
                "poor_count": poor_count,
                "moderate_count": moderate_count,
                "good_count": good_count,
                "excellent_count": excellent_count
            })

            processed_count += 1

            if total_issues < min_issues:
                min_issues = total_issues
                winner_data = {
                    "dataset_id": d_id,
                    "filename": record.filename,
                    "profile": profile,
                    "outliers": outliers,
                    "correlations": correlations,
                    "quality_assessment": qa,
                    "cleaning_comparison": {
                        "metrics": comparison_metrics,
                        "download_url": f"/api/download-cleaned/{d_id}" if comparison_metrics else None
                    }
                }
        except Exception as e:
            print(f"Error processing {d_id} during comparison: {e}")
            comparison_results.append({
                "dataset_id": d_id,
                "filename": record.filename if record else "unknown",
                "error": f"Unable to analyze dataset: {str(e)}"
            })

    if processed_count == 0:
        raise HTTPException(status_code=500, detail="Comparison failed to process any of the provided datasets.")

    if not winner_data:
        valid_res = [res for res in comparison_results if "error" not in res]
        if valid_res:
            first_id = valid_res[0]["dataset_id"]
            rec = db.query(DatasetRecord).filter(DatasetRecord.id == first_id).first()
            if rec:
                df = load_dataframe(rec.filepath)
                profile = generate_profile(df)
                outliers = detect_outliers(df, profile["numeric_features"])
                correlations = calculate_correlations(df, profile["numeric_features"])
                qa = generate_dataset_quality_assessment(profile, outliers)
                _, _, comparison_metrics = execute_cleaning_pipeline(rec.filepath)
                winner_data = {
                    "dataset_id": first_id,
                    "filename": rec.filename,
                    "profile": profile,
                    "outliers": outliers,
                    "correlations": correlations,
                    "quality_assessment": qa,
                    "cleaning_comparison": {
                        "metrics": comparison_metrics,
                        "download_url": f"/api/download-cleaned/{first_id}" if comparison_metrics else None
                    }
                }

    winner_data["ai_explanation"] = get_ai_explanation(winner_data["quality_assessment"], winner_data["profile"], winner_data["outliers"])
    return sanitize_json_data({"comparison": comparison_results, "winner": winner_data})