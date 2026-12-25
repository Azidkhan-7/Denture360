from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.adapters.notifications import NotificationPayload, get_notification_adapter
from app.adapters.rfid import (
    DetectionEventPayload,
    ReaderRegistrationPayload,
    TagRegistrationPayload,
    get_rfid_adapter,
)
from app.database import get_db
from app.models import (
    Caregiver,
    CaregiverLink,
    Denture,
    Patient,
    RfidDetection,
    RfidDevice,
    RfidReader,
    User,
)
from app.schemas.care import (
    RfidConnectRequest,
    RfidDetectionCreate,
    RfidReaderCreate,
    RfidRegisterRequest,
)
from app.security import utcnow
from app.services.permissions import (
    assert_can_view_patient,
    get_current_user,
    get_patient_for_user,
)

router = APIRouter(prefix="/trackers", tags=["Find My Denture (RFID)"])


def _serialize_tracker(db: Session, dev: RfidDevice) -> dict:
    denture = db.get(Denture, dev.denture_id)
    reader = db.get(RfidReader, dev.last_reader_id) if dev.last_reader_id else None
    adapter = get_rfid_adapter()
    return {
        "id": dev.id,
        "denture_id": dev.denture_id,
        "denture_code": denture.denture_code if denture else "",
        "denture_label": denture.label if denture else "",
        "denture_type": denture.denture_type if denture else "",
        "patient_id": dev.patient_id,
        "tag_uid": dev.tag_uid,
        "label": dev.label,
        "hardware_adapter": dev.hardware_adapter,
        "is_simulated": dev.is_simulated,
        "data_source_label": "SIMULATED DEMO DATA — Phase 1" if dev.is_simulated else "ESP32 RFID Hardware",
        "tracking_disclaimer": "Proximity-based RFID detection only. Does not provide GPS coordinates.",
        "connection_status": dev.connection_status,
        "battery_percent": dev.battery_percent,
        "last_reader": {
            "id": reader.id,
            "reader_code": reader.reader_code,
            "name": reader.name,
            "location_label": reader.location_label,
        } if reader else None,
        "last_detected_location": dev.last_detected_location,
        "last_detected_at": dev.last_detected_at.isoformat() if dev.last_detected_at else None,
        "adapter_meta": adapter.build_status_meta(),
    }


@router.get("/readers")
def list_readers(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    readers = db.query(RfidReader).order_by(RfidReader.name.asc()).all()
    return [
        {
            "id": r.id,
            "reader_code": r.reader_code,
            "name": r.name,
            "location_label": r.location_label,
            "room_label": r.room_label,
            "hardware_type": r.hardware_type,
            "is_online": r.is_online,
            "is_simulated": r.is_simulated,
            "last_heartbeat_at": r.last_heartbeat_at.isoformat() if r.last_heartbeat_at else None,
        }
        for r in readers
    ]


@router.post("/readers", status_code=status.HTTP_201_CREATED)
def register_reader(
    payload: RfidReaderCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    adapter = get_rfid_adapter()
    meta = adapter.register_reader(
        ReaderRegistrationPayload(
            reader_code=payload.reader_code,
            name=payload.name,
            location_label=payload.location_label,
            room_label=payload.room_label,
        )
    )
    code = meta["reader_code"]
    if db.query(RfidReader).filter(RfidReader.reader_code == code).first():
        raise HTTPException(status_code=409, detail="Reader code already registered.")
    reader = RfidReader(
        reader_code=code,
        name=payload.name.strip(),
        location_label=payload.location_label.strip(),
        room_label=payload.room_label,
        hardware_type=meta["hardware_type"],
        is_simulated=meta["is_simulated"],
        is_online=True,
        last_heartbeat_at=utcnow(),
    )
    db.add(reader)
    db.commit()
    db.refresh(reader)
    return {
        "id": reader.id,
        "reader_code": reader.reader_code,
        "name": reader.name,
        "location_label": reader.location_label,
        "is_simulated": reader.is_simulated,
    }


@router.get("")
def list_trackers(
    patient_id: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if patient_id:
        patient = db.get(Patient, patient_id)
        if not patient:
            raise HTTPException(status_code=404, detail="Patient not found.")
        assert_can_view_patient(db, current_user, patient)
        devices = db.query(RfidDevice).filter(RfidDevice.patient_id == patient.id).all()
    elif current_user.role == "patient":
        p = get_patient_for_user(db, current_user)
        devices = db.query(RfidDevice).filter(RfidDevice.patient_id == p.id).all()
    elif current_user.role == "caregiver":
        cg = db.query(Caregiver).filter(Caregiver.user_id == current_user.id).first()
        ids = [
            l.patient_id
            for l in db.query(CaregiverLink)
            .filter(CaregiverLink.caregiver_id == cg.id, CaregiverLink.status == "approved")
            .all()
        ] if cg else []
        devices = db.query(RfidDevice).filter(RfidDevice.patient_id.in_(ids)).all() if ids else []
    elif current_user.role == "doctor":
        from app.models import Doctor

        doc = db.query(Doctor).filter(Doctor.user_id == current_user.id).first()
        ids = [p.id for p in db.query(Patient).filter(Patient.assigned_doctor_id == doc.id).all()] if doc else []
        devices = db.query(RfidDevice).filter(RfidDevice.patient_id.in_(ids)).all() if ids else []
    else:
        devices = db.query(RfidDevice).all()

    return [_serialize_tracker(db, d) for d in devices]


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_tracker(
    payload: RfidRegisterRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    denture = db.get(Denture, payload.denture_id)
    if not denture:
        raise HTTPException(status_code=404, detail="Denture not found.")
    patient = db.get(Patient, denture.patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    assert_can_view_patient(db, current_user, patient)

    if db.query(RfidDevice).filter(RfidDevice.denture_id == denture.id).first():
        raise HTTPException(status_code=409, detail="This denture already has a registered RFID tag.")

    adapter = get_rfid_adapter()
    meta = adapter.register_tag(
        TagRegistrationPayload(
            tag_uid=payload.tag_uid,
            denture_id=denture.id,
            patient_id=patient.id,
            label=payload.label,
        )
    )
    if db.query(RfidDevice).filter(RfidDevice.tag_uid == meta["tag_uid"]).first():
        raise HTTPException(status_code=409, detail="Tag UID is already paired to another denture.")

    device = RfidDevice(
        denture_id=denture.id,
        patient_id=patient.id,
        tag_uid=meta["tag_uid"],
        label=payload.label.strip(),
        hardware_adapter=meta["adapter"],
        is_simulated=meta["is_simulated"],
        connection_status=meta["connection_status"],
        battery_percent=None,  # Passive RFID tags have no battery
    )
    db.add(device)
    db.commit()
    db.refresh(device)
    return _serialize_tracker(db, device)


@router.post("/connect")
def connect_tracker(
    payload: RfidConnectRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    device = db.get(RfidDevice, payload.tracker_id)
    if not device:
        raise HTTPException(status_code=404, detail="Tracker not found.")
    patient = db.get(Patient, device.patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    assert_can_view_patient(db, current_user, patient)

    device.connection_status = payload.connection_status
    if payload.reader_code:
        reader = db.query(RfidReader).filter(RfidReader.reader_code == payload.reader_code.upper()).first()
        if not reader:
            raise HTTPException(status_code=404, detail="RFID reader not found.")
        device.last_reader_id = reader.id
        device.last_detected_location = reader.location_label
        device.last_detected_at = utcnow()
    db.commit()
    db.refresh(device)
    return _serialize_tracker(db, device)


@router.post("/detections", status_code=status.HTTP_201_CREATED)
def record_detection(
    payload: RfidDetectionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    device = None
    if payload.tracker_id:
        device = db.get(RfidDevice, payload.tracker_id)
    elif payload.tag_uid:
        device = db.query(RfidDevice).filter(RfidDevice.tag_uid == payload.tag_uid.upper()).first()
    if not device:
        raise HTTPException(status_code=404, detail="Registered RFID tag not found.")

    patient = db.get(Patient, device.patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    assert_can_view_patient(db, current_user, patient)

    reader = db.query(RfidReader).filter(RfidReader.reader_code == payload.reader_code.upper()).first()
    if not reader:
        raise HTTPException(status_code=404, detail="RFID reader not found.")

    reported_loc = payload.reported_location or reader.location_label
    now = utcnow()
    adapter = get_rfid_adapter()
    result = adapter.ingest_detection(
        DetectionEventPayload(
            tag_uid=device.tag_uid,
            reader_code=reader.reader_code,
            reported_location=reported_loc,
            signal_strength_rssi=payload.signal_strength_rssi,
            proximity_zone=payload.proximity_zone,
            detected_at=now,
            notes=payload.notes,
        )
    )

    alert_gen = bool(result["alert_recommended"])
    det = RfidDetection(
        rfid_device_id=device.id,
        rfid_reader_id=reader.id,
        reported_location=reported_loc,
        signal_strength_rssi=result["signal_strength_rssi"],
        proximity_zone=payload.proximity_zone,
        is_simulated=result["is_simulated"],
        data_source=result["data_source"],
        alert_generated=alert_gen,
        notes=payload.notes,
        detected_at=now,
    )
    db.add(det)

    device.last_reader_id = reader.id
    device.last_detected_location = reported_loc
    device.last_detected_at = now
    device.connection_status = "standby" if payload.proximity_zone == "out_of_range" else "connected"
    reader.last_heartbeat_at = now

    if alert_gen:
        notifier = get_notification_adapter()
        title_prefix = "[SIMULATED] " if result["is_simulated"] else ""
        body_msg = (
            f"{device.label} moved out of proximity range of {reader.name} ({reported_loc}). "
            "Check the usual bedside soaking case. (Proximity RFID only — not GPS.)"
        )
        notifier.dispatch(
            db,
            NotificationPayload(
                user_id=patient.user_id,
                category="rfid_demo_alert" if result["is_simulated"] else "rfid_alert",
                title=f"{title_prefix}Denture proximity check",
                body=body_msg,
                severity="warning",
                is_simulated=result["is_simulated"],
                metadata={"tracker_id": device.id, "detection_id": det.id},
            ),
        )
        links = (
            db.query(CaregiverLink)
            .filter(
                CaregiverLink.patient_id == patient.id,
                CaregiverLink.status == "approved",
                CaregiverLink.notify_rfid_alerts.is_(True),
            )
            .all()
        )
        for l in links:
            cg = db.get(Caregiver, l.caregiver_id)
            if cg:
                notifier.dispatch(
                    db,
                    NotificationPayload(
                        user_id=cg.user_id,
                        category="rfid_demo_alert" if result["is_simulated"] else "rfid_alert",
                        title=f"{title_prefix}Proximity alert: {device.label}",
                        body=body_msg,
                        severity="warning",
                        is_simulated=result["is_simulated"],
                        metadata={"tracker_id": device.id},
                    ),
                )

    db.commit()
    db.refresh(det)
    return {
        "id": det.id,
        "tracker_id": device.id,
        "reader_code": reader.reader_code,
        "reader_name": reader.name,
        "reported_location": det.reported_location,
        "signal_strength_rssi": det.signal_strength_rssi,
        "proximity_zone": det.proximity_zone,
        "is_simulated": det.is_simulated,
        "data_source": det.data_source,
        "alert_generated": det.alert_generated,
        "notes": det.notes,
        "detected_at": det.detected_at.isoformat(),
    }


@router.get("/{tracker_id}/status")
def get_tracker_status(
    tracker_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    device = db.get(RfidDevice, tracker_id)
    if not device:
        raise HTTPException(status_code=404, detail="Tracker not found.")
    patient = db.get(Patient, device.patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    assert_can_view_patient(db, current_user, patient)
    return _serialize_tracker(db, device)


@router.get("/{tracker_id}/history")
def get_tracker_history(
    tracker_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    device = db.get(RfidDevice, tracker_id)
    if not device:
        raise HTTPException(status_code=404, detail="Tracker not found.")
    patient = db.get(Patient, device.patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    assert_can_view_patient(db, current_user, patient)
    rows = (
        db.query(RfidDetection)
        .filter(RfidDetection.rfid_device_id == device.id)
        .order_by(RfidDetection.detected_at.desc())
        .limit(50)
        .all()
    )
    out = []
    for r in rows:
        reader = db.get(RfidReader, r.rfid_reader_id) if r.rfid_reader_id else None
        out.append(
            {
                "id": r.id,
                "reader_name": reader.name if reader else "Unknown Reader",
                "reader_code": reader.reader_code if reader else "",
                "reported_location": r.reported_location,
                "signal_strength_rssi": r.signal_strength_rssi,
                "proximity_zone": r.proximity_zone,
                "is_simulated": r.is_simulated,
                "data_source": r.data_source,
                "alert_generated": r.alert_generated,
                "notes": r.notes,
                "detected_at": r.detected_at.isoformat(),
            }
        )
    return out
