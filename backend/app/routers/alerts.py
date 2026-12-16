"""알림 센터 — 위험 알림 + 알림(Notification) + 알림 설정"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import audit, get_current_user, require_admin, require_write
from ..models import (
    AnalysisJob, Notification, NotificationDelivery, NotificationSetting, RiskAlert, User,
)
from ..schemas import NotificationSettingUpdate

router = APIRouter(prefix="/api", tags=["alerts"])

SEVERITY_ORDER = {"심각": 0, "위험": 1, "주의": 2, "관심": 3, "정상": 4}


@router.get("/alerts")
def list_alerts(status: str | None = None, severity: str | None = None,
                category: str | None = None,
                user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    base = db.query(RiskAlert).filter(RiskAlert.company_id == user.company_id)
    all_rows = base.order_by(RiskAlert.created_at.desc()).all()
    unread = sum(a.status == "unread" for a in all_rows)
    acknowledged = len(all_rows) - unread
    urgent = sum(a.status == "unread" and a.severity in ("심각", "위험") for a in all_rows)
    major = sum(a.status != "acknowledged" and a.severity in ("심각", "위험", "주의") for a in all_rows)
    q = base
    if status:
        q = q.filter(RiskAlert.status == status)
    if severity:
        q = q.filter(RiskAlert.severity == severity)
    if category:
        q = q.filter(RiskAlert.category == category)
    rows = q.order_by(RiskAlert.created_at.desc()).all()
    rows.sort(key=lambda a: (SEVERITY_ORDER.get(a.severity, 9),
                             -(a.created_at.timestamp() if a.created_at else 0)))
    last_job = db.query(AnalysisJob).filter(
        AnalysisJob.company_id == user.company_id,
        AnalysisJob.status == "done",
    ).order_by(AnalysisJob.finished_at.desc(), AnalysisJob.id.desc()).first()
    return {
        "summary": {"total": len(all_rows), "unread": unread, "acknowledged": acknowledged,
                    "urgent": urgent, "major": major,
                    "last_monitored_at": last_job.finished_at.isoformat() if last_job and last_job.finished_at else None},
        "categories": sorted({a.category for a in all_rows if a.category}),
        "items": [{
            "id": a.id, "severity": a.severity, "category": a.category,
            "title": a.title, "message": a.message, "status": a.status,
            "related_type": a.related_type, "related_id": a.related_id,
            "basis_date": (None if a.related_type.startswith(("risk:erp:", "risk:kpi:")) else a.related_type.rsplit(":", 1)[-1]) if a.related_type.startswith("risk:") else None,
            "created_at": a.created_at.isoformat() if a.created_at else "",
        } for a in rows],
    }


@router.patch("/alerts/{alert_id}")
def update_alert(alert_id: int, body: dict, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    a = db.get(RiskAlert, alert_id)
    if not a or a.company_id != user.company_id:
        raise HTTPException(404, "알림을 찾을 수 없습니다.")
    status = body.get("status")
    if status not in ("unread", "read", "acknowledged"):
        raise HTTPException(400, "올바르지 않은 상태입니다.")
    a.status = status
    audit(db, user, "ALERT_UPDATE", "risk_alert", a.id, f"상태 → {status}")
    db.commit()
    return {"id": a.id, "status": a.status}


@router.get("/notifications")
def list_notifications(user: User = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    rows = (
        db.query(Notification)
        .filter(Notification.company_id == user.company_id)
        .order_by(Notification.created_at.desc()).limit(100).all()
    )
    unread = sum(1 for n in rows if not n.is_read)
    return {
        "unread": unread,
        "items": [{
            "id": n.id, "ntype": n.ntype, "title": n.title, "message": n.message,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat() if n.created_at else "",
        } for n in rows],
    }


@router.patch("/notifications/{notif_id}/read")
def read_notification(notif_id: int, user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    n = db.get(Notification, notif_id)
    if not n or n.company_id != user.company_id:
        raise HTTPException(404, "알림을 찾을 수 없습니다.")
    n.is_read = True
    db.commit()
    return {"id": n.id, "is_read": True}


@router.post("/notifications/read-all")
def read_all_notifications(user: User = Depends(get_current_user),
                           db: Session = Depends(get_db)):
    rows = db.query(Notification).filter(
        Notification.company_id == user.company_id, Notification.is_read == False).all()  # noqa: E712
    for n in rows:
        n.is_read = True
    db.commit()
    return {"updated": len(rows)}


@router.get("/notification-settings")
def get_settings(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    st = db.query(NotificationSetting).filter(
        NotificationSetting.company_id == user.company_id).first()
    if not st:
        st = NotificationSetting(company_id=user.company_id)
        db.add(st)
        db.commit()
        db.refresh(st)
    return {
        "risk_alert": st.risk_alert, "important_news": st.important_news,
        "kpi_change": st.kpi_change, "analysis_done": st.analysis_done,
        "weekly_summary": st.weekly_summary,
        "email_enabled": st.email_enabled, "kakao_enabled": st.kakao_enabled,
        "email_address": st.email_address, "kakao_phone": st.kakao_phone,
        "note": "외부 발송은 큐를 거쳐 실제 발송됩니다. SMTP/카카오 키 미설정 시 '발송 대기'로 남고 설정 후 자동 발송됩니다.",
    }


@router.put("/notification-settings")
def update_settings(body: NotificationSettingUpdate,
                    user: User = Depends(require_write), db: Session = Depends(get_db)):
    st = db.query(NotificationSetting).filter(
        NotificationSetting.company_id == user.company_id).first()
    if not st:
        st = NotificationSetting(company_id=user.company_id)
        db.add(st)
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(st, k, v)
    audit(db, user, "SETTINGS_UPDATE", "notification_settings", st.id)
    db.commit()
    return get_settings(user, db)


@router.get("/deliveries")
def list_deliveries(status: str | None = None, limit: int = 50,
                    user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    """외부 발송 이력 — 이메일/카카오 발송 큐의 상태 조회."""
    q = db.query(NotificationDelivery).filter(
        NotificationDelivery.company_id == user.company_id)
    if status:
        q = q.filter(NotificationDelivery.status == status)
    rows = q.order_by(NotificationDelivery.created_at.desc()).limit(min(limit, 200)).all()
    return {
        "items": [{
            "id": d.id, "channel": d.channel, "address": d.address,
            "title": d.title, "status": d.status, "attempts": d.attempts,
            "last_error": d.last_error,
            "created_at": d.created_at.isoformat() if d.created_at else "",
            "sent_at": d.sent_at.isoformat() if d.sent_at else "",
        } for d in rows],
    }
