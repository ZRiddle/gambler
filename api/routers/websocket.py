import asyncio
import json
from datetime import datetime

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import func

from api.database import SessionLocal
from api.models.bet import Bet

router = APIRouter()


class ConnectionManager:
    def __init__(self):
        self.active: list[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.append(ws)

    def disconnect(self, ws: WebSocket):
        self.active.remove(ws)

    async def broadcast(self, data: dict):
        message = json.dumps(data, default=str)
        for ws in list(self.active):
            try:
                await ws.send_text(message)
            except Exception:
                self.active.remove(ws)


manager = ConnectionManager()


@router.websocket("/ws/live")
async def websocket_live(ws: WebSocket):
    await manager.connect(ws)
    last_bet_id = _get_max_bet_id()
    try:
        while True:
            await asyncio.sleep(5)
            current_max = _get_max_bet_id()
            if current_max and current_max > (last_bet_id or 0):
                new_bets = _get_new_bets(last_bet_id or 0)
                for bet_data in new_bets:
                    await manager.broadcast({
                        "type": "new_bet",
                        "data": bet_data,
                    })
                last_bet_id = current_max
            # Send heartbeat
            try:
                await ws.send_text(json.dumps({"type": "heartbeat"}))
            except Exception:
                break
    except WebSocketDisconnect:
        manager.disconnect(ws)


def _get_max_bet_id() -> int | None:
    db = SessionLocal()
    try:
        return db.query(func.max(Bet.id)).scalar()
    finally:
        db.close()


def _get_new_bets(after_id: int) -> list[dict]:
    db = SessionLocal()
    try:
        bets = (
            db.query(Bet)
            .filter(Bet.id > after_id, Bet.status == "SUCCESS")
            .order_by(Bet.id.asc())
            .all()
        )
        results = []
        for b in bets:
            event = b.event
            line = b.line
            book = b.book
            alert = b.alert
            results.append({
                "id": b.id,
                "book_name": book.name if book else "Unknown",
                "book_id": b.book_id,
                "event_name": event.name if event else "Unknown",
                "league": event.league if event else "",
                "sport": event.sport.name if event and event.sport else "",
                "market": line.market if line else "",
                "period": line.period if line else "",
                "line_name": line.name if line else "",
                "odds": b.odds,
                "bet_amount": b.bet_amount or 0,
                "to_win": b.to_win or 0,
                "status": str(b.status),
                "created_at": b.created_at.isoformat() if b.created_at else None,
                "event_start": event.start_date.isoformat() if event and event.start_date else None,
                "edge_pct": alert.perc_change if alert else None,
            })
        return results
    finally:
        db.close()
