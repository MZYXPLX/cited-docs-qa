"""The routes behind the Evaluation screen. Runs are read from the reports `cited eval` writes."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app import evaluation
from app.config import Settings, get_settings
from app.schemas import ApiError, EvalQuestionDetail, EvalRun, EvalRunDetail

logger = logging.getLogger(__name__)
router = APIRouter()

_NOT_FOUND = {status.HTTP_404_NOT_FOUND: {"model": ApiError}}


def get_reports(
    settings: Annotated[Settings, Depends(get_settings)],
) -> list[evaluation.Report]:
    """Newest first. A file that is not a whole report is skipped."""
    directory = settings.eval_reports_dir or evaluation.REPORTS
    reports = []
    for path in directory.glob("*.json"):
        try:
            reports.append(evaluation.Report.model_validate_json(path.read_bytes()))
        except (OSError, ValueError) as error:
            logger.warning("Skipping the report %s: %s", path.name, type(error).__name__)
    return sorted(reports, key=lambda report: report.started_at, reverse=True)


Reports = Annotated[list[evaluation.Report], Depends(get_reports)]


def _find(reports: list[evaluation.Report], run_id: str) -> evaluation.Report:
    # The id is only ever compared, never made into a path.
    for report in reports:
        if report.run_id == run_id:
            return report
    raise HTTPException(404, "No such run.")


@router.get("/eval/runs", operation_id="listEvalRuns")
def list_eval_runs(reports: Reports) -> list[EvalRun]:
    return [EvalRun.model_validate(report.model_dump()) for report in reports]


@router.get("/eval/runs/{run_id}", operation_id="getEvalRun", responses=_NOT_FOUND)
def get_eval_run(run_id: str, reports: Reports) -> EvalRunDetail:
    return EvalRunDetail.model_validate(_find(reports, run_id).model_dump())


@router.get(
    "/eval/runs/{run_id}/questions/{question_id}",
    operation_id="getEvalQuestion",
    responses=_NOT_FOUND,
)
def get_eval_question(run_id: str, question_id: str, reports: Reports) -> EvalQuestionDetail:
    for result in _find(reports, run_id).results:
        if result.question_id == question_id:
            return EvalQuestionDetail.model_validate(result.model_dump())
    raise HTTPException(404, "No such question in this run.")
