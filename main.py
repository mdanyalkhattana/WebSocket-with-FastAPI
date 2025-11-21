from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import json
from sqlalchemy.orm import Session
from database import SessionLocal,Base, engine


from repositories.chat_messages import ChatRepository
from schemas.chat_messages import ChatMessageCreate


# ---------------------------------------------------
# FastAPI App & Static Files
# ---------------------------------------------------
app = FastAPI()
Base.metadata.create_all(bind=engine)
app.mount("/templates", StaticFiles(directory="templates"), name="templates")


@app.get("/")
async def get_homepage():
    return FileResponse("templates/index.html")


# ---------------------------------------------------
# Connection Manager (Better, Scalable Handling)
# ---------------------------------------------------
class ConnectionManager:
    def __init__(self):
        self.active_connections: dict[WebSocket, str] = {}

    async def connect(self, websocket: WebSocket, username: str):
        await websocket.accept()
        self.active_connections[websocket] = username
        print(f"Client connected: {username}")

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            username = self.active_connections[websocket]
            del self.active_connections[websocket]
            print(f"Client disconnected: {username}")

    async def broadcast(self, message: dict):
        text_data = json.dumps(message)
        remove_list = []

        for connection in self.active_connections:
            try:
                await connection.send_text(text_data)
            except Exception:
                remove_list.append(connection)

        # Remove dead connections safely
        for conn in remove_list:
            self.disconnect(conn)


manager = ConnectionManager()


# ---------------------------------------------------
# WebSocket Chat Endpoint
# ---------------------------------------------------
@app.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket):

    username = websocket.query_params.get("username")
    if not username:
        await websocket.close()
        return

    db: Session = SessionLocal()

    # Connect user
    await manager.connect(websocket, username)

    # ---------------------------------------------
    # 1. Load last 50 chat messages from DB
    # ---------------------------------------------
    history = ChatRepository.get_last_messages(db, limit=50)

    # Convert ORM objects to JSON-serializable dicts
    history_payload = [
        {
            "type": "history",
            "id": msg.id,
            "username": msg.username,
            "text": msg.message,
            "timestamp": str(msg.timestamp),
        }
        for msg in reversed(history)   # reversed = oldest → newest order
    ]

    # Send history ONLY to this user
    await websocket.send_text(json.dumps({
        "type": "chat_history",
        "messages": history_payload
    }))

    # Announce joining
    await manager.broadcast({
        "type": "message",
        "username": "SYSTEM",
        "text": f"🟢 {username} joined"
    })

    try:
        while True:
            data = await websocket.receive_text()
            data = json.loads(data)

            # New message
            if data["type"] == "message":
                msg_text = data["text"]

                saved = ChatRepository.create(
                    db, ChatMessageCreate(username=username, message=msg_text)
                )

                await manager.broadcast({
                    "type": "message",
                    "id": saved.id,
                    "username": username,
                    "text": msg_text,
                    "timestamp": str(saved.timestamp)
                })

            # Delete event
            if data["type"] == "delete":
                await manager.broadcast({
                    "type": "delete",
                    "msg_id": data["msg_id"]
                })

    except WebSocketDisconnect:
        pass

    finally:
        manager.disconnect(websocket)
        db.close()

        await manager.broadcast({
            "type": "message",
            "username": "SYSTEM",
            "text": f"🔴 {username} left"
        })
