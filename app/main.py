import os
import socket
from datetime import datetime, timezone
from typing import List, Optional

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import Base, engine, get_db
from app.models import Task
from app.schemas import TaskCreate, TaskOut, TaskStatus, TaskUpdate

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Cloud Task Tracker API",
    description="Task & Project Tracker API deployed on AWS (EC2 + RDS PostgreSQL + Private S3).",
    version="1.0.0",
)

S3_BUCKET = os.getenv("S3_BUCKET_NAME", "").strip()
AWS_REGION = os.getenv("AWS_REGION", "ap-southeast-2")


def get_s3_client():
    return boto3.client("s3", region_name=AWS_REGION)


@app.get("/health", tags=["System"])
def health_check(db: Session = Depends(get_db)):
    """Verify API availability and database connectivity."""
    try:
        db.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database unavailable: {exc}",
        )
    return {
        "status": "ok",
        "database": db_status,
        "s3_configured": bool(S3_BUCKET),
        "host": socket.gethostname(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/tasks", response_model=TaskOut, status_code=status.HTTP_201_CREATED, tags=["Tasks"])
def create_task(payload: TaskCreate, db: Session = Depends(get_db)):
    task = Task(title=payload.title, description=payload.description, status=payload.status.value)
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@app.get("/tasks", response_model=List[TaskOut], tags=["Tasks"])
def list_tasks(
    status_filter: Optional[TaskStatus] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
):
    query = db.query(Task)
    if status_filter is not None:
        query = query.filter(Task.status == status_filter.value)
    return query.order_by(Task.id.desc()).all()


@app.get("/tasks/{task_id}", response_model=TaskOut, tags=["Tasks"])
def get_task(task_id: int, db: Session = Depends(get_db)):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return task


@app.put("/tasks/{task_id}", response_model=TaskOut, tags=["Tasks"])
def update_task(task_id: int, payload: TaskUpdate, db: Session = Depends(get_db)):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    if payload.title is not None:
        task.title = payload.title
    if payload.description is not None:
        task.description = payload.description
    if payload.status is not None:
        task.status = payload.status.value

    db.commit()
    db.refresh(task)
    return task


@app.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Tasks"])
def delete_task(task_id: int, db: Session = Depends(get_db)):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    db.delete(task)
    db.commit()
    return None


@app.post("/tasks/{task_id}/attachment", response_model=TaskOut, tags=["Attachments"])
async def upload_attachment(
    task_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Upload a file attachment for a task to a private Amazon S3 bucket."""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    if not S3_BUCKET:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="S3_BUCKET_NAME is not configured",
        )

    safe_name = os.path.basename(file.filename or "attachment.bin")
    object_key = f"tasks/{task_id}/{safe_name}"

    try:
        s3 = get_s3_client()
        s3.upload_fileobj(file.file, S3_BUCKET, object_key)
    except (BotoCoreError, ClientError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to upload to S3: {exc}",
        )

    task.attachment_key = object_key
    db.commit()
    db.refresh(task)
    return task


@app.get("/tasks/{task_id}/attachment", tags=["Attachments"])
def get_attachment_url(task_id: int, db: Session = Depends(get_db)):
    """Generate a temporary presigned URL (5 minutes) for a private S3 attachment."""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    if not task.attachment_key:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task has no attachment")
    if not S3_BUCKET:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="S3_BUCKET_NAME is not configured",
        )

    try:
        s3 = get_s3_client()
        url = s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": S3_BUCKET, "Key": task.attachment_key},
            ExpiresIn=300,
        )
    except (BotoCoreError, ClientError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to generate presigned URL: {exc}",
        )

    return {"task_id": task_id, "attachment_key": task.attachment_key, "presigned_url": url}
