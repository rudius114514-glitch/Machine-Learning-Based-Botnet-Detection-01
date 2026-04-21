from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response

from ..schemas.detection import (
    CompareTaskResponse,
    DetectionResponse,
    FeatureScheme,
    FeatureLabSchemeCreateRequest,
    FeatureLabSchemeDescriptor,
    ModelDescriptor,
    ResultHistoryItem,
    SampleDescriptor,
    StrategyRecommendationResponse,
)
from ..services.feature_lab_service import (
    create_feature_lab_scheme,
    delete_feature_lab_scheme,
    get_feature_lab_snapshot,
    list_feature_lab_schemes,
)
from ..services.model_service import (
    export_result_csv,
    get_feature_schemes,
    get_model_metrics,
    get_result_history,
    get_result_analysis,
    get_result_records,
    get_sample_datasets,
    get_strategy_recommendation,
    list_models,
    load_dataframe_from_upload,
    run_threshold_scan_workflow,
    run_compare_detection_workflow,
    run_detection_workflow,
    run_sample_detection_workflow,
)
from ..services.result_store import result_store

router = APIRouter()


@router.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/models", response_model=list[ModelDescriptor])
def get_models() -> list[ModelDescriptor]:
    return list_models()


@router.get("/features", response_model=list[FeatureScheme])
def get_features() -> list[FeatureScheme]:
    return get_feature_schemes()


@router.get("/metrics")
def get_metrics() -> dict[str, object]:
    return get_model_metrics()


@router.get("/lab/feature-selection")
def get_feature_selection_lab(refresh: bool = Query(False)) -> dict[str, object]:
    try:
        return get_feature_lab_snapshot(force_refresh=refresh)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/lab/feature-schemes", response_model=list[FeatureLabSchemeDescriptor])
def get_feature_lab_schemes(task_type: Optional[str] = Query(None)) -> list[FeatureLabSchemeDescriptor]:
    try:
        return [FeatureLabSchemeDescriptor.model_validate(item) for item in list_feature_lab_schemes(task_type=task_type)]
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/lab/feature-schemes")
def create_feature_lab_scheme_payload(payload: FeatureLabSchemeCreateRequest) -> dict[str, object]:
    try:
        scheme = create_feature_lab_scheme(
            scheme_name=payload.scheme_name,
            task_type=payload.task_type,
            creation_mode=payload.creation_mode,
            top_k=payload.top_k,
            features=payload.features,
            description=payload.description,
        )
        snapshot = get_feature_lab_snapshot(force_refresh=True)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "scheme": FeatureLabSchemeDescriptor.model_validate(scheme),
        "snapshot": snapshot,
    }


@router.delete("/lab/feature-schemes/{scheme_key}")
def delete_feature_lab_scheme_payload(scheme_key: str) -> dict[str, object]:
    deleted = delete_feature_lab_scheme(scheme_key)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Scheme not found: {scheme_key}")
    snapshot = get_feature_lab_snapshot(force_refresh=True)
    return {
        "scheme_key": scheme_key,
        "deleted": True,
        "snapshot": snapshot,
    }


@router.get("/strategy/recommendation", response_model=StrategyRecommendationResponse)
def get_strategy_recommendations() -> StrategyRecommendationResponse:
    try:
        return get_strategy_recommendation()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/samples", response_model=list[SampleDescriptor])
def get_samples() -> list[SampleDescriptor]:
    return get_sample_datasets()


@router.post("/upload")
async def upload_preview(file: UploadFile = File(...)) -> dict[str, object]:
    df = await load_dataframe_from_upload(file)
    preview = df.head(20).fillna("").to_dict(orient="records")
    return {
        "filename": file.filename,
        "rows": len(df),
        "columns": list(df.columns),
        "preview": preview,
    }


@router.post("/detect/full", response_model=DetectionResponse)
async def detect_full(
    file: UploadFile = File(...),
    model_key: str = Form("random_forest"),
    threshold: float = Form(0.50),
    high_risk_threshold: float = Form(0.85),
    feature_scheme: str = Form("top20"),
    top_n: int = Form(10),
) -> DetectionResponse:
    try:
        df = await load_dataframe_from_upload(file)
        payload = run_detection_workflow(
            df_raw=df,
            filename=file.filename or "uploaded.csv",
            model_key=model_key,
            threshold=threshold,
            high_risk_threshold=high_risk_threshold,
            feature_scheme=feature_scheme,
            top_n=top_n,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return DetectionResponse.model_validate(payload)


@router.post("/detect/sample", response_model=DetectionResponse)
def detect_sample(
    sample_key: str = Form(...),
    model_key: str = Form("random_forest"),
    threshold: float = Form(0.50),
    high_risk_threshold: float = Form(0.85),
    feature_scheme: str = Form("top20"),
    top_n: int = Form(10),
) -> DetectionResponse:
    try:
        payload = run_sample_detection_workflow(
            sample_key=sample_key,
            model_key=model_key,
            threshold=threshold,
            high_risk_threshold=high_risk_threshold,
            feature_scheme=feature_scheme,
            top_n=top_n,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return DetectionResponse.model_validate(payload)


@router.post("/detect/compare", response_model=CompareTaskResponse)
async def detect_compare(
    file: Optional[UploadFile] = File(None),
    input_mode: str = Form("sample"),
    sample_key: Optional[str] = Form(None),
    model_keys: list[str] = Form(...),
    threshold: float = Form(0.50),
    high_risk_threshold: float = Form(0.85),
    feature_scheme: str = Form("top20"),
    top_n: int = Form(10),
) -> CompareTaskResponse:
    try:
        normalized_model_keys: list[str] = []
        for item in model_keys:
            normalized_model_keys.extend([value.strip() for value in item.split(",") if value.strip()])
        if not normalized_model_keys:
            raise ValueError("Compare mode requires at least one model.")

        if input_mode == "sample":
            if not sample_key:
                raise ValueError("Sample compare mode requires a sample_key.")
            payload = run_compare_detection_workflow(
                sample_key=sample_key,
                model_keys=normalized_model_keys,
                threshold=threshold,
                high_risk_threshold=high_risk_threshold,
                feature_scheme=feature_scheme,
                top_n=top_n,
            )
        else:
            if file is None:
                raise ValueError("Upload compare mode requires a file.")
            df = await load_dataframe_from_upload(file)
            payload = run_compare_detection_workflow(
                df_raw=df,
                filename=file.filename or "uploaded.csv",
                model_keys=normalized_model_keys,
                threshold=threshold,
                high_risk_threshold=high_risk_threshold,
                feature_scheme=feature_scheme,
                top_n=top_n,
            )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return CompareTaskResponse.model_validate(payload)


@router.post("/evaluate/threshold-scan")
async def evaluate_threshold_scan(
    file: Optional[UploadFile] = File(None),
    input_mode: str = Form("sample"),
    sample_key: Optional[str] = Form(None),
    model_key: str = Form("random_forest"),
    feature_scheme: str = Form("top20"),
    threshold_start: float = Form(0.1),
    threshold_end: float = Form(0.95),
    steps: int = Form(9),
    high_risk_threshold: float = Form(0.85),
) -> dict[str, object]:
    try:
        if input_mode == "sample":
            if not sample_key:
                raise ValueError("Sample evaluation mode requires a sample_key.")
            payload = run_threshold_scan_workflow(
                sample_key=sample_key,
                model_key=model_key,
                feature_scheme=feature_scheme,
                threshold_start=threshold_start,
                threshold_end=threshold_end,
                steps=steps,
                high_risk_threshold=high_risk_threshold,
            )
        else:
            if file is None:
                raise ValueError("Upload evaluation mode requires a file.")
            df = await load_dataframe_from_upload(file)
            payload = run_threshold_scan_workflow(
                df_raw=df,
                filename=file.filename or "uploaded.csv",
                model_key=model_key,
                feature_scheme=feature_scheme,
                threshold_start=threshold_start,
                threshold_end=threshold_end,
                steps=steps,
                high_risk_threshold=high_risk_threshold,
            )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return payload


@router.get("/results", response_model=list[ResultHistoryItem])
def list_results() -> list[ResultHistoryItem]:
    return get_result_history()


@router.delete("/results/{task_id}")
def delete_result(task_id: str) -> dict[str, object]:
    deleted = result_store.delete(task_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Task not found: {task_id}")
    return {"task_id": task_id, "deleted": True}


@router.get("/results/{task_id}/analysis")
def get_result_analysis_payload(task_id: str) -> dict[str, object]:
    try:
        return get_result_analysis(task_id)
    except (FileNotFoundError, ValueError) as exc:
        status_code = 404 if isinstance(exc, FileNotFoundError) else 400
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc


@router.get("/results/{task_id}/records")
def get_result_records_payload(
    task_id: str,
    model_key: Optional[str] = Query(None),
    page: int = Query(1),
    page_size: int = Query(10),
    behavior_type: Optional[str] = Query(None),
    risk_level: Optional[str] = Query(None),
    source_ip: Optional[str] = Query(None),
) -> dict[str, object]:
    try:
        return get_result_records(
            task_id,
            model_key=model_key,
            page=page,
            page_size=page_size,
            behavior_type=behavior_type,
            risk_level=risk_level,
            source_ip=source_ip,
        )
    except (FileNotFoundError, ValueError) as exc:
        status_code = 404 if isinstance(exc, FileNotFoundError) else 400
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc


@router.get("/results/{task_id}", response_model=DetectionResponse)
def get_result(task_id: str) -> DetectionResponse:
    payload = result_store.get(task_id)
    if payload is None:
        raise HTTPException(status_code=404, detail=f"Task not found: {task_id}")
    return DetectionResponse.model_validate(payload)


@router.get("/export/{task_id}")
def export_result(task_id: str) -> Response:
    try:
        csv_content = export_result_csv(task_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return Response(
        content=csv_content.encode("utf-8-sig"),
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="botnet_result_{task_id}.csv"',
        },
    )
