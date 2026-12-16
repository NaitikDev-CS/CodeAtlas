from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models import Project
from backend.app.schemas import (
    AIRequest,
    AIResponse,
    ChangeSetRequest,
    ImpactRequest,
    ImpactPathRequest,
    ProjectDetail,
    ProjectList,
    ProjectSummary,
    ScenarioRequest,
)
from backend.app.models import ImpactReport
from backend.app.services.ai import (
    AIProviderError,
    answer_question,
)
from backend.app.services.ai_providers import (
    AIProviderConfigurationError,
    AIProviderCredentialStoreError,
    get_provider_config,
    get_assistant_tone,
)
from backend.app.services.analysis import analyze_project
from backend.app.services.ingestion import ingest_zip
from backend.app.services.impact import (
    analyze_change_set,
    analyze_component,
    analyze_scenario,
)

router = APIRouter(prefix="/api/projects", tags=["projects"])


def _to_summary(project: Project) -> ProjectSummary:
    return ProjectSummary(
        id=project.id,
        name=project.name,
        status=project.status,
        error=project.error,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


def _analysis_for(project: Project) -> dict | None:
    if not project.analysis_json:
        return None
    analysis = json.loads(project.analysis_json)
    if "quality" not in analysis or "overview" not in analysis:
        analysis = analyze_project(Path(project.source_root))
        project.analysis_json = json.dumps(analysis)
    return analysis


@router.get("", response_model=ProjectList)
def list_projects(db: Session = Depends(get_db)) -> ProjectList:
    projects = db.query(Project).order_by(Project.created_at.desc()).all()
    return ProjectList(items=[_to_summary(project) for project in projects])


@router.post("", response_model=ProjectDetail, status_code=201)
async def create_project(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> ProjectDetail:
    name = Path(file.filename or "Uploaded project").stem
    project = Project(name=name, source_root="", status="processing")
    db.add(project)
    db.commit()
    db.refresh(project)

    try:
        root = await ingest_zip(file, project.id)
        project.source_root = str(root.resolve())
        project.analysis_json = json.dumps(analyze_project(root))
        project.status = "ready"
    except Exception as exc:
        project.status = "error"
        project.error = str(exc)
        db.commit()
        raise
    db.commit()
    db.refresh(project)
    return ProjectDetail(
        **_to_summary(project).model_dump(),
        analysis=_analysis_for(project),
    )


@router.get("/compare")
def compare_projects(left: int, right: int, db: Session = Depends(get_db)) -> dict:
    projects = {
        project.id: project
        for project in db.query(Project).filter(Project.id.in_([left, right])).all()
    }
    if left not in projects or right not in projects:
        raise HTTPException(status_code=404, detail="Both projects must exist")
    if any(project.status != "ready" or not project.analysis_json for project in projects.values()):
        raise HTTPException(status_code=409, detail="Both projects must be ready")
    a = _analysis_for(projects[left])
    b = _analysis_for(projects[right])
    if a is None or b is None:
        raise HTTPException(status_code=409, detail="Both projects must have analysis")
    db.commit()
    files_a = {
        node["data"]["path"]: node
        for node in a["graph"]["nodes"]
        if node["type"] == "file"
    }
    files_b = {
        node["data"]["path"]: node
        for node in b["graph"]["nodes"]
        if node["type"] == "file"
    }
    symbols_a = {
        node["label"]: node
        for node in a["graph"]["nodes"]
        if node["type"] != "file"
    }
    symbols_b = {
        node["label"]: node
        for node in b["graph"]["nodes"]
        if node["type"] != "file"
    }
    return {
        "left": {"id": left, "name": projects[left].name},
        "right": {"id": right, "name": projects[right].name},
        "files": {
            "added": sorted(set(files_b) - set(files_a)),
            "removed": sorted(set(files_a) - set(files_b)),
        },
        "symbols": {
            "added": sorted(set(symbols_b) - set(symbols_a)),
            "removed": sorted(set(symbols_a) - set(symbols_b)),
        },
        "metrics": {
            "left": {
                "files": a["project"]["file_count"],
                "symbols": a["project"]["symbol_count"],
                "findings": a["quality"]["summary"]["total"],
            },
            "right": {
                "files": b["project"]["file_count"],
                "symbols": b["project"]["symbol_count"],
                "findings": b["quality"]["summary"]["total"],
            },
        },
    }


@router.get("/{project_id}", response_model=ProjectDetail)
def get_project(project_id: int, db: Session = Depends(get_db)) -> ProjectDetail:
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return ProjectDetail(
        **_to_summary(project).model_dump(),
        analysis=_analysis_for(project),
    )


@router.get("/{project_id}/files")
def get_source_file(
    project_id: int,
    path: str = Query(..., min_length=1),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    project = db.get(Project, project_id)
    if not project or project.status != "ready":
        raise HTTPException(status_code=404, detail="Ready project not found")
    root = Path(project.source_root).resolve()
    source = (root / path).resolve()
    if source != root and root not in source.parents:
        raise HTTPException(status_code=400, detail="Invalid source path")
    if not source.is_file():
        raise HTTPException(status_code=404, detail="Source file not found")
    try:
        content = source.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=415, detail="Source file is not UTF-8 text") from exc
    return {"path": path, "content": content}


@router.get("/{project_id}/search")
def search_project(
    project_id: int,
    q: str = Query(..., min_length=1),
    db: Session = Depends(get_db),
) -> dict:
    project = db.get(Project, project_id)
    if not project or project.status != "ready" or not project.analysis_json:
        raise HTTPException(status_code=404, detail="Ready project not found")
    analysis = json.loads(project.analysis_json)
    needle = q.lower()
    nodes = [
        node for node in analysis["graph"]["nodes"]
        if needle in node["label"].lower()
        or needle in node["data"].get("file", "").lower()
        or needle in node["data"].get("path", "").lower()
    ]
    return {"items": nodes[:100]}


def _get_ready_analysis(project_id: int, db: Session) -> tuple[Project, dict]:
    project = db.get(Project, project_id)
    if not project or project.status != "ready" or not project.analysis_json:
        raise HTTPException(status_code=404, detail="Ready project not found")
    analysis = json.loads(project.analysis_json)
    return project, analysis


@router.post("/{project_id}/impact")
def analyze_impact(
    project_id: int,
    request: ImpactRequest,
    db: Session = Depends(get_db),
) -> dict:
    project, analysis = _get_ready_analysis(project_id, db)
    try:
        report = analyze_component(
            analysis,
            request.component_id,
            request.depth,
            request.direction,
            request.relationship_types,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    report_row = ImpactReport(
        project_id=project.id,
        kind="component",
        component_id=request.component_id,
        title=f"Impact analysis: {report['selected']['label']}",
        report_json=json.dumps(report),
    )
    db.add(report_row)
    db.commit()
    db.refresh(report_row)
    report["report_id"] = report_row.id
    report["created_at"] = report_row.created_at.isoformat()
    return report


@router.post("/{project_id}/impact/path")
def get_impact_path(
    project_id: int,
    request: ImpactPathRequest,
    db: Session = Depends(get_db),
) -> dict:
    _, analysis = _get_ready_analysis(project_id, db)
    try:
        report = analyze_component(
            analysis,
            request.component_id,
            request.depth,
            "both",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    for finding in report["affected"]:
        if finding["component_id"] == request.target_id:
            return {
                "source_id": request.component_id,
                "target_id": request.target_id,
                "path": finding["relationship_path"],
                "confidence": finding["confidence"],
            }
    raise HTTPException(status_code=404, detail="No static impact path found")


@router.post("/{project_id}/impact/scenario")
def analyze_scenario_endpoint(
    project_id: int,
    request: ScenarioRequest,
    db: Session = Depends(get_db),
) -> dict:
    project, analysis = _get_ready_analysis(project_id, db)
    try:
        report = analyze_scenario(
            analysis,
            request.component_id,
            request.description,
            request.category,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    row = ImpactReport(
        project_id=project.id,
        kind="scenario",
        component_id=request.component_id,
        title=f"Hypothesis: {request.category}",
        report_json=json.dumps(report),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    report["report_id"] = row.id
    report["created_at"] = row.created_at.isoformat()
    return report


@router.post("/{project_id}/impact/change-set")
def analyze_change_set_endpoint(
    project_id: int,
    request: ChangeSetRequest,
    db: Session = Depends(get_db),
) -> dict:
    project, analysis = _get_ready_analysis(project_id, db)
    report = analyze_change_set(analysis, request.diff)
    row = ImpactReport(
        project_id=project.id,
        kind="change-set",
        component_id=None,
        title=f"Change set: {report['summary']['changed_file_count']} files",
        report_json=json.dumps(report),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    report["report_id"] = row.id
    report["created_at"] = row.created_at.isoformat()
    return report


@router.get("/{project_id}/impact/reports")
def list_impact_reports(project_id: int, db: Session = Depends(get_db)) -> dict:
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    rows = (
        db.query(ImpactReport)
        .filter(ImpactReport.project_id == project_id)
        .order_by(ImpactReport.created_at.desc())
        .all()
    )
    return {
        "items": [
            {
                "id": row.id,
                "kind": row.kind,
                "component_id": row.component_id,
                "title": row.title,
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        ]
    }


@router.get("/{project_id}/impact/reports/{report_id}")
def get_impact_report(project_id: int, report_id: int, db: Session = Depends(get_db)) -> dict:
    row = db.query(ImpactReport).filter(
        ImpactReport.id == report_id,
        ImpactReport.project_id == project_id,
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Impact report not found")
    report = json.loads(row.report_json)
    report["report_id"] = row.id
    report["created_at"] = row.created_at.isoformat()
    return report


@router.post("/{project_id}/impact/reports/{report_id}/assessment")
async def assess_impact_report(
    project_id: int,
    report_id: int,
    request: AIRequest,
    db: Session = Depends(get_db),
) -> AIResponse:
    project, analysis = _get_ready_analysis(project_id, db)
    row = db.query(ImpactReport).filter(
        ImpactReport.id == report_id,
        ImpactReport.project_id == project_id,
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Impact report not found")
    impact_report = json.loads(row.report_json)
    impact_context = json.dumps(impact_report, indent=2)[:18000]
    question = (
        f"{request.question}\n\n"
        "Use this deterministic impact report as the only impact-relationship evidence:\n"
        f"{impact_context}\n\n"
        "Clearly separate verified static findings, inferred findings, and AI hypotheses."
    )
    try:
        answer, evidence, provider = await answer_question(
            analysis,
            question,
            "impact",
            request.node_id or row.component_id,
            Path(project.source_root),
            request.file,
            request.start_line,
            request.end_line,
            request.conversation,
            get_provider_config(db),
            assistant_tone=get_assistant_tone(db),
        )
    except AIProviderConfigurationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except AIProviderCredentialStoreError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except AIProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return AIResponse(answer=answer, evidence=evidence, provider=provider)


@router.delete("/{project_id}", status_code=204)
def delete_project(project_id: int, db: Session = Depends(get_db)) -> None:
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    db.delete(project)
    db.commit()


@router.post("/{project_id}/ai", response_model=AIResponse)
async def ask_ai(
    project_id: int,
    request: AIRequest,
    db: Session = Depends(get_db),
) -> AIResponse:
    project = db.get(Project, project_id)
    if not project or project.status != "ready" or not project.analysis_json:
        raise HTTPException(status_code=404, detail="Ready project not found")
    try:
        answer, evidence, provider = await answer_question(
            json.loads(project.analysis_json),
            request.question,
            request.scope,
            request.node_id,
            Path(project.source_root),
            request.file,
            request.start_line,
            request.end_line,
            request.conversation,
            get_provider_config(db),
            assistant_tone=get_assistant_tone(db),
        )
    except AIProviderConfigurationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except AIProviderCredentialStoreError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except AIProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return AIResponse(answer=answer, evidence=evidence, provider=provider)
