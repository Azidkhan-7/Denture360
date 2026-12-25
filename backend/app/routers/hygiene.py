from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import CareTask, Patient, TaskLog, User
from app.schemas.care import CareTaskCreate, TaskCompleteRequest
from app.security import utcnow
from app.services.permissions import (
    assert_can_view_patient,
    get_current_user,
    get_patient_for_user,
)

router = APIRouter(tags=["Hygiene & Activity"])


@router.get("/tasks/today")
def get_today_tasks(
    patient_id: str | None = Query(default=None),
    target_date: date | None = Query(default=None, alias="date"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if patient_id:
        patient = db.get(Patient, patient_id)
        if not patient:
            raise HTTPException(status_code=404, detail="Patient not found.")
        assert_can_view_patient(db, current_user, patient)
    else:
        patient = get_patient_for_user(db, current_user)

    log_day = target_date or date.today()
    tasks = (
        db.query(CareTask)
        .filter(CareTask.patient_id == patient.id, CareTask.is_active.is_(True))
        .order_by(CareTask.sort_order.asc(), CareTask.scheduled_time.asc())
        .all()
    )
    logs = {
        l.care_task_id: l
        for l in db.query(TaskLog).filter(TaskLog.patient_id == patient.id, TaskLog.log_date == log_day).all()
    }

    items = []
    counts = {"completed": 0, "skipped": 0, "not_confirmed": 0, "not_recorded": 0}
    for t in tasks:
        lg = logs.get(t.id)
        st = lg.status if lg else "not_recorded"
        counts[st] = counts.get(st, 0) + 1
        items.append(
            {
                "id": t.id,
                "patient_id": t.patient_id,
                "title": t.title,
                "title_hi": t.title_hi,
                "title_mr": t.title_mr,
                "instructions": t.instructions,
                "routine_period": t.routine_period,
                "scheduled_time": t.scheduled_time,
                "is_doctor_prescribed": t.is_doctor_prescribed,
                "status": st,
                "log_date": log_day.isoformat(),
                "completed_at": lg.completed_at.isoformat() if lg and lg.completed_at else None,
                "notes": lg.notes if lg else None,
            }
        )

    return {
        "patient_id": patient.id,
        "date": log_day.isoformat(),
        "counts": counts,
        "total": len(items),
        "completion_rate": round((counts["completed"] / len(items)) * 100) if items else 0,
        "tasks": items,
    }


@router.post("/tasks", status_code=status.HTTP_201_CREATED)
def create_care_task(
    payload: CareTaskCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.patient_id:
        patient = db.get(Patient, payload.patient_id)
        if not patient:
            raise HTTPException(status_code=404, detail="Patient not found.")
        assert_can_view_patient(db, current_user, patient)
    else:
        patient = get_patient_for_user(db, current_user)

    task = CareTask(
        patient_id=patient.id,
        created_by_user_id=current_user.id,
        title=payload.title.strip(),
        title_hi=payload.title_hi,
        title_mr=payload.title_mr,
        instructions=payload.instructions.strip(),
        routine_period=payload.routine_period,
        scheduled_time=payload.scheduled_time,
        is_doctor_prescribed=payload.is_doctor_prescribed or current_user.role == "doctor",
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return {
        "id": task.id,
        "patient_id": task.patient_id,
        "title": task.title,
        "title_hi": task.title_hi,
        "title_mr": task.title_mr,
        "instructions": task.instructions,
        "routine_period": task.routine_period,
        "scheduled_time": task.scheduled_time,
        "is_doctor_prescribed": task.is_doctor_prescribed,
        "status": "not_recorded",
    }


@router.post("/tasks/{task_id}/complete")
def complete_task(
    task_id: str,
    payload: TaskCompleteRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = db.get(CareTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Care task not found.")
    patient = db.get(Patient, task.patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    assert_can_view_patient(db, current_user, patient)

    log_day = payload.log_date or date.today()
    log = (
        db.query(TaskLog)
        .filter(TaskLog.care_task_id == task.id, TaskLog.log_date == log_day)
        .first()
    )
    if not log:
        log = TaskLog(
            care_task_id=task.id,
            patient_id=patient.id,
            log_date=log_day,
        )
        db.add(log)

    log.status = payload.status
    log.notes = payload.notes
    log.recorded_by_user_id = current_user.id
    log.completed_at = utcnow() if payload.status == "completed" else None

    db.commit()
    db.refresh(log)
    return {
        "id": log.id,
        "care_task_id": task.id,
        "log_date": log.log_date.isoformat(),
        "status": log.status,
        "completed_at": log.completed_at.isoformat() if log.completed_at else None,
        "notes": log.notes,
        "encouragement": (
            "Wonderful job keeping up with your comfort routine today."
            if log.status == "completed"
            else "Thank you for checking in. We are here whenever you are ready."
        ),
    }


@router.get("/patients/{patient_id}/activity")
def get_patient_activity(
    patient_id: str,
    days: int = Query(default=14, ge=1, le=90),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = db.get(Patient, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    assert_can_view_patient(db, current_user, patient)

    total_tasks = (
        db.query(CareTask).filter(CareTask.patient_id == patient.id, CareTask.is_active.is_(True)).count()
    )
    start_day = date.today() - timedelta(days=days - 1)
    logs = (
        db.query(TaskLog)
        .filter(TaskLog.patient_id == patient.id, TaskLog.log_date >= start_day)
        .all()
    )
    by_day: dict[date, list[TaskLog]] = {}
    for l in logs:
        by_day.setdefault(l.log_date, []).append(l)

    series = []
    totals = {"completed": 0, "skipped": 0, "not_confirmed": 0, "not_recorded": 0}
    for i in range(days):
        d = start_day + timedelta(days=i)
        dlogs = by_day.get(d, [])
        c = sum(1 for x in dlogs if x.status == "completed")
        sk = sum(1 for x in dlogs if x.status == "skipped")
        nc = sum(1 for x in dlogs if x.status == "not_confirmed")
        recorded_explicit_nr = sum(1 for x in dlogs if x.status == "not_recorded")
        unlogged = max(0, total_tasks - (c + sk + nc + recorded_explicit_nr))
        nr = recorded_explicit_nr + unlogged

        totals["completed"] += c
        totals["skipped"] += sk
        totals["not_confirmed"] += nc
        totals["not_recorded"] += nr
        series.append(
            {
                "date": d.isoformat(),
                "label": d.strftime("%d %b"),
                "completed": c,
                "skipped": sk,
                "not_confirmed": nc,
                "not_recorded": nr,
            }
        )

    denom = max(1, days * max(1, total_tasks))
    return {
        "patient_id": patient.id,
        "days": days,
        "daily_tasks_count": total_tasks,
        "totals": totals,
        "adherence_percent": round((totals["completed"] / denom) * 100),
        "series": series,
    }
