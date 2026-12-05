import logging
import os
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from src.backend.database import get_db
from src.backend.models import (
    NotificationDB,
    SupportAttachmentDB,
    SupportConversationDB,
    SupportMessageDB,
    UserDB,
    utcnow,
)
from src.backend.schemas import (
    SupportAttachmentResponse,
    SupportConversationCreateRequest,
    SupportConversationResponse,
    SupportConversationStatusRequest,
    SupportMessageCreateRequest,
    SupportMessageResponse,
)
from src.backend.security import get_current_user, require_admin, require_client

router = APIRouter(tags=["support"])
logger = logging.getLogger(__name__)

SUPPORT_UPLOAD_DIR = Path(
    os.getenv("SUPPORT_UPLOAD_DIR", "data/support_uploads"),
)
MAX_ATTACHMENT_BYTES = 25 * 1024 * 1024
MAX_ATTACHMENTS_PER_MESSAGE = 5
ALLOWED_ATTACHMENT_TYPES = {
    ".jpg": ("image/jpeg", "JPEG image"),
    ".jpeg": ("image/jpeg", "JPEG image"),
    ".png": ("image/png", "PNG image"),
    ".gif": ("image/gif", "GIF image"),
    ".webp": ("image/webp", "WebP image"),
    ".mp4": ("video/mp4", "MP4 video"),
    ".mov": ("video/quicktime", "QuickTime video"),
    ".webm": ("video/webm", "WebM video"),
    ".mp3": ("audio/mpeg", "MP3 audio"),
    ".m4a": ("audio/mp4", "M4A audio"),
    ".aac": ("audio/aac", "AAC audio"),
    ".wav": ("audio/wav", "WAV audio"),
    ".ogg": ("audio/ogg", "OGG audio"),
    ".pdf": ("application/pdf", "PDF document"),
    ".txt": ("text/plain", "Text document"),
    ".csv": ("text/csv", "CSV document"),
    ".doc": ("application/msword", "Word document"),
    ".docx": (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "Word document",
    ),
    ".xls": ("application/vnd.ms-excel", "Excel document"),
    ".xlsx": (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "Excel document",
    ),
}


def _conversation_response(
    conversation: SupportConversationDB,
    requester: UserDB,
) -> dict:
    return {
        "id": conversation.id,
        "user_id": conversation.user_id,
        "subject": conversation.subject,
        "status": conversation.status,
        "created_at": conversation.created_at,
        "updated_at": conversation.updated_at,
        "requester_name": f"{requester.first_name} {requester.last_name}".strip(),
    }


def _attachment_response(attachment: SupportAttachmentDB) -> dict:
    return {
        "id": attachment.id,
        "filename": attachment.original_name,
        "content_type": attachment.content_type,
        "size": attachment.size,
        "download_url": f"/support/attachments/{attachment.id}/download",
    }


def _message_response(
    message: SupportMessageDB,
    sender: UserDB,
    attachments: list[SupportAttachmentDB] | None = None,
) -> dict:
    return {
        "id": message.id,
        "sender_name": f"{sender.first_name} {sender.last_name}".strip(),
        "sender_role": sender.role,
        "body": message.body,
        "created_at": message.created_at,
        "attachments": [
            _attachment_response(attachment)
            for attachment in attachments or []
        ],
    }


def _get_conversation(
    conversation_id: int,
    db: Session,
    user_id: int | None = None,
) -> SupportConversationDB:
    query = db.query(SupportConversationDB).filter(
        SupportConversationDB.id == conversation_id,
    )
    if user_id is not None:
        query = query.filter(SupportConversationDB.user_id == user_id)
    conversation = query.first()
    if conversation is None:
        raise HTTPException(status_code=404, detail="Обращение не найдено")
    return conversation


def _get_messages(conversation_id: int, db: Session) -> list[dict]:
    rows = (
        db.query(SupportMessageDB, UserDB)
        .join(UserDB, SupportMessageDB.sender_id == UserDB.id)
        .filter(SupportMessageDB.conversation_id == conversation_id)
        .order_by(SupportMessageDB.created_at, SupportMessageDB.id)
        .all()
    )
    message_ids = [message.id for message, _ in rows]
    attachments_by_message: dict[int, list[SupportAttachmentDB]] = {}
    if message_ids:
        attachments = (
            db.query(SupportAttachmentDB)
            .filter(SupportAttachmentDB.message_id.in_(message_ids))
            .order_by(SupportAttachmentDB.id)
            .all()
        )
        for attachment in attachments:
            attachments_by_message.setdefault(
                attachment.message_id,
                [],
            ).append(attachment)
    return [
        _message_response(
            message,
            sender,
            attachments_by_message.get(message.id),
        )
        for message, sender in rows
    ]


def _notify_admins(db: Session, message: str) -> None:
    admins = db.query(UserDB).filter(UserDB.role == "admin").all()
    for admin in admins:
        db.add(NotificationDB(
            user_id=admin.id,
            type="support_message",
            message=message,
        ))


async def _store_uploads(
    uploads: list[UploadFile],
) -> list[tuple[str, str, int, Path]]:
    if len(uploads) > MAX_ATTACHMENTS_PER_MESSAGE:
        raise HTTPException(
            status_code=413,
            detail=f"Можно прикрепить не более {MAX_ATTACHMENTS_PER_MESSAGE} файлов.",
        )

    SUPPORT_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    stored_files = []
    created_paths = []
    try:
        for upload in uploads:
            original_name = Path(
                (upload.filename or "").replace("\\", "/"),
            ).name
            original_name = "".join(
                character for character in original_name
                if character.isprintable()
            ).strip()
            suffix = Path(original_name).suffix.lower()
            attachment_type = ALLOWED_ATTACHMENT_TYPES.get(suffix)
            if not original_name or not attachment_type:
                raise HTTPException(
                    status_code=415,
                    detail="Этот формат файла не поддерживается.",
                )
            if len(original_name) > 255:
                raise HTTPException(
                    status_code=413,
                    detail="Имя файла не должно превышать 255 символов.",
                )

            stored_path = SUPPORT_UPLOAD_DIR / f"{uuid.uuid4().hex}{suffix}"
            created_paths.append(stored_path)
            size = 0
            with stored_path.open("xb") as destination:
                while chunk := await upload.read(1024 * 1024):
                    size += len(chunk)
                    if size > MAX_ATTACHMENT_BYTES:
                        raise HTTPException(
                            status_code=413,
                            detail="Размер одного файла не должен превышать 25 МБ.",
                        )
                    destination.write(chunk)
            if size == 0:
                raise HTTPException(
                    status_code=422,
                    detail="Нельзя прикрепить пустой файл.",
                )
            stored_files.append((
                original_name,
                attachment_type[0],
                size,
                stored_path,
            ))
    except (HTTPException, OSError):
        for stored_path in created_paths:
            try:
                stored_path.unlink(missing_ok=True)
            except OSError:
                logger.exception("Failed to remove a partially stored support attachment")
        raise

    return stored_files


async def _create_message(
    conversation: SupportConversationDB,
    sender: UserDB,
    body: str,
    uploads: list[UploadFile],
    db: Session,
) -> dict:
    normalized_body = body.strip()
    if not normalized_body and not uploads:
        raise HTTPException(
            status_code=422,
            detail="Введите сообщение или прикрепите файл.",
        )
    if len(normalized_body) > 5000:
        raise HTTPException(
            status_code=422,
            detail="Сообщение не должно превышать 5000 символов.",
        )

    stored_files = await _store_uploads(uploads)
    now = utcnow()
    message = SupportMessageDB(
        conversation_id=conversation.id,
        sender_id=sender.id,
        body=normalized_body,
        created_at=now,
    )
    conversation.updated_at = now
    db.add(message)
    try:
        db.flush()
        attachments = [
            SupportAttachmentDB(
                message_id=message.id,
                original_name=original_name,
                stored_name=stored_path.name,
                content_type=content_type,
                size=size,
                created_at=now,
            )
            for original_name, content_type, size, stored_path in stored_files
        ]
        db.add_all(attachments)
        if sender.role == "admin":
            db.add(NotificationDB(
                user_id=conversation.user_id,
                type="support_message",
                message=f"Ответ администрации по обращению «{conversation.subject}».",
            ))
        else:
            _notify_admins(
                db,
                f"Новое сообщение от {sender.first_name} {sender.last_name} "
                f"по обращению «{conversation.subject}».",
            )
        db.commit()
        db.refresh(message)
    except SQLAlchemyError as ex:
        db.rollback()
        for _, _, _, stored_path in stored_files:
            try:
                stored_path.unlink(missing_ok=True)
            except OSError:
                logger.exception("Failed to remove an uncommitted support attachment")
        logger.exception("Failed to save a support message with attachments")
        raise HTTPException(
            status_code=500,
            detail="Не удалось сохранить сообщение и вложения.",
        ) from ex

    return _message_response(message, sender, attachments)


@router.get(
    "/support/conversations",
    response_model=list[SupportConversationResponse],
)
def get_user_conversations(
    db: Session = Depends(get_db),
    user: UserDB = Depends(require_client),
):
    conversations = (
        db.query(SupportConversationDB)
        .filter(SupportConversationDB.user_id == user.id)
        .order_by(SupportConversationDB.updated_at.desc())
        .all()
    )
    return [
        _conversation_response(conversation, user)
        for conversation in conversations
    ]


@router.post(
    "/support/conversations",
    response_model=SupportConversationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_user_conversation(
    request: SupportConversationCreateRequest,
    db: Session = Depends(get_db),
    user: UserDB = Depends(require_client),
):
    now = utcnow()
    conversation = SupportConversationDB(
        user_id=user.id,
        subject=request.subject,
        status="OPEN",
        created_at=now,
        updated_at=now,
    )
    db.add(conversation)
    db.flush()
    db.add(SupportMessageDB(
        conversation_id=conversation.id,
        sender_id=user.id,
        body=request.message,
        created_at=now,
    ))
    _notify_admins(
        db,
        f"Новое обращение «{conversation.subject}» от "
        f"{user.first_name} {user.last_name}.",
    )
    db.commit()
    db.refresh(conversation)
    return _conversation_response(conversation, user)


@router.get(
    "/support/conversations/{conversation_id}/messages",
    response_model=list[SupportMessageResponse],
)
def get_user_conversation_messages(
    conversation_id: int,
    db: Session = Depends(get_db),
    user: UserDB = Depends(require_client),
):
    _get_conversation(conversation_id, db, user.id)
    return _get_messages(conversation_id, db)


@router.post(
    "/support/conversations/{conversation_id}/messages",
    response_model=SupportMessageResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_user_message(
    conversation_id: int,
    request: SupportMessageCreateRequest,
    db: Session = Depends(get_db),
    user: UserDB = Depends(require_client),
):
    conversation = _get_conversation(conversation_id, db, user.id)
    if conversation.status != "OPEN":
        raise HTTPException(status_code=409, detail="Обращение закрыто")

    return await _create_message(conversation, user, request.body, [], db)


@router.post(
    "/support/conversations/{conversation_id}/messages/attachments",
    response_model=SupportMessageResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_user_message_with_attachments(
    conversation_id: int,
    body: str = Form(default=""),
    files: list[UploadFile] = File(default=[]),
    db: Session = Depends(get_db),
    user: UserDB = Depends(require_client),
):
    conversation = _get_conversation(conversation_id, db, user.id)
    if conversation.status != "OPEN":
        raise HTTPException(status_code=409, detail="Обращение закрыто")
    return await _create_message(conversation, user, body, files, db)


@router.get(
    "/admin/support/conversations",
    response_model=list[SupportConversationResponse],
)
def get_all_conversations(
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    rows = (
        db.query(SupportConversationDB, UserDB)
        .join(UserDB, SupportConversationDB.user_id == UserDB.id)
        .order_by(SupportConversationDB.updated_at.desc())
        .all()
    )
    return [
        _conversation_response(conversation, requester)
        for conversation, requester in rows
    ]


@router.get(
    "/admin/support/conversations/{conversation_id}/messages",
    response_model=list[SupportMessageResponse],
)
def get_admin_conversation_messages(
    conversation_id: int,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    _get_conversation(conversation_id, db)
    return _get_messages(conversation_id, db)


@router.post(
    "/admin/support/conversations/{conversation_id}/messages",
    response_model=SupportMessageResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_admin_message(
    conversation_id: int,
    request: SupportMessageCreateRequest,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    conversation = _get_conversation(conversation_id, db)
    if conversation.status != "OPEN":
        raise HTTPException(status_code=409, detail="Обращение закрыто")

    return await _create_message(conversation, admin, request.body, [], db)


@router.post(
    "/admin/support/conversations/{conversation_id}/messages/attachments",
    response_model=SupportMessageResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_admin_message_with_attachments(
    conversation_id: int,
    body: str = Form(default=""),
    files: list[UploadFile] = File(default=[]),
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    conversation = _get_conversation(conversation_id, db)
    if conversation.status != "OPEN":
        raise HTTPException(status_code=409, detail="Обращение закрыто")
    return await _create_message(conversation, admin, body, files, db)


@router.get("/support/attachments/{attachment_id}/download")
def download_support_attachment(
    attachment_id: int,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    if user.role not in {"admin", "client"}:
        raise HTTPException(status_code=403, detail="Недостаточно прав")
    row = (
        db.query(SupportAttachmentDB, SupportMessageDB, SupportConversationDB)
        .join(
            SupportMessageDB,
            SupportAttachmentDB.message_id == SupportMessageDB.id,
        )
        .join(
            SupportConversationDB,
            SupportMessageDB.conversation_id == SupportConversationDB.id,
        )
        .filter(SupportAttachmentDB.id == attachment_id)
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Файл не найден")
    attachment, _, conversation = row
    if user.role != "admin" and conversation.user_id != user.id:
        raise HTTPException(status_code=404, detail="Файл не найден")
    stored_name = Path(attachment.stored_name).name
    file_path = SUPPORT_UPLOAD_DIR / stored_name
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="Файл не найден")
    return FileResponse(
        file_path,
        media_type="application/octet-stream",
        filename=attachment.original_name,
    )


@router.patch(
    "/admin/support/conversations/{conversation_id}",
    response_model=SupportConversationResponse,
)
def update_conversation_status(
    conversation_id: int,
    request: SupportConversationStatusRequest,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    conversation = _get_conversation(conversation_id, db)
    conversation.status = request.status
    conversation.updated_at = utcnow()
    db.commit()
    db.refresh(conversation)
    requester = db.query(UserDB).filter(UserDB.id == conversation.user_id).first()
    if requester is None:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    return _conversation_response(conversation, requester)
