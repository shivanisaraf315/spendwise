import csv
import hashlib
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from app.identity.authentication import Owner
from app.ledger.repository import repository
from app.ledger.tables import accounts, categories
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool

from . import repository as batches
from .service import (
    MAX_BYTES,
    Upload,
    detect,
    duplicates,
    parse,
    read_csv,
    review_token,
)

router = APIRouter(prefix="/api/v1/imports", tags=["CSV"])


@router.get("/sample")
def sample(owner: Owner):
    # Fixed synthetic text only. No spreadsheet formulas or user-provided cells.
    return Response(
        "Date,Description,Debit,Credit,Reference,Category,Balance,Currency\r\n2025-04-15,Synthetic lunch,150.50,,DEMO-1,Food,849.50,INR\r\n2025-04-16,Synthetic salary,,500,DEMO-2,Salary,1349.50,INR\r\n",
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="spendwise-synthetic.csv"'
        },
    )


@router.get("")
def history(request: Request, owner: Owner, page: int = Query(1, ge=1, le=100000)):
    with repository(request, owner) as repo:
        rows = batches.history(repo, (page - 1) * 10)
        return {"batches": rows[:10], "more": len(rows) > 10}


def process(request, owner, body):
    try:
        upload = Upload.model_validate_json(body)
        if len(upload.text.encode()) > MAX_BYTES:
            raise HTTPException(413)
        headers, raw = read_csv(upload.text)
        digest = hashlib.sha256(
            upload.text.removeprefix("\ufeff").replace("\r\n", "\n").encode()
        ).hexdigest()
        with repository(request, owner) as repo:
            account = repo.rows(accounts).get(upload.account)
            if not account:
                raise HTTPException(404)
            if account.archived:
                raise HTTPException(409)
            prior = batches.previous(repo, account.id, digest)
            completed = set(prior.accepted_rows or []) if prior else set()
            can_retry = bool(prior and completed and prior.accepted < len(raw))
            if prior and (not can_retry or not upload.retry):
                return {
                    "duplicate": True,
                    "accepted": 0,
                    "id": prior.id,
                    "total": prior.total,
                    "previously_imported": prior.accepted,
                    "can_retry": can_retry,
                }
            if upload.mapping is None and not upload.confirm:
                return {
                    "headers": headers,
                    **detect(headers, raw),
                    "total": len(raw),
                }
            rows = parse(
                upload,
                account,
                repo.rows(categories),
                datetime.now(ZoneInfo(repo.timezone)).date(),
                headers,
                raw,
            )
            rows = [row for row in rows if row["number"] not in completed]
            duplicates(rows, batches.candidates(repo, account.id, rows))
            token = review_token(
                [owner.uid, account.id, digest, sorted(completed), rows]
            )
            if not upload.confirm:
                return jsonable_encoder(
                    {"rows": rows, "preview": token}, custom_encoder={Decimal: str}
                )
            if token != upload.preview:
                raise HTTPException(409)
            selected = set(upload.selected)
            if selected & completed:
                raise HTTPException(409)
            entries = [
                r["entry"] for r in rows if r["number"] in selected and "entry" in r
            ]
            if not entries or len(entries) != len(upload.selected):
                raise HTTPException(422)
            batch = batches.save(
                repo, account.id, digest, entries, len(raw), sorted(selected), prior
            )
            skipped = [
                {
                    "number": r["number"],
                    "reason": r.get("error")
                    or " · ".join(r["flags"])
                    or "Not selected",
                }
                for r in rows
                if r["number"] not in selected
            ]
            return {
                "id": batch,
                "accepted": len(entries),
                "total": len(raw),
                "previously_imported": len(completed),
                "skipped": skipped,
                "can_retry": bool(skipped),
                "invalid": sum("error" in r for r in rows),
                "duplicates": sum("Possible duplicate" in r["flags"] for r in rows),
            }
    except (ValueError, csv.Error, OverflowError) as exc:
        raise HTTPException(422) from exc


@router.post("")
async def upload(request: Request, owner: Owner):
    if request.headers.get("content-type", "").split(";")[0] != "application/json":
        raise HTTPException(415)
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_BYTES * 3:
            raise HTTPException(413)
        body.extend(chunk)
    return await run_in_threadpool(process, request, owner, body)
