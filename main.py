# Import FastAPI and required classes
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import json
# Create FastAPI app instance
app = FastAPI()

# Mount 'static' folder at URL path '/static'
app.mount("/templates", StaticFiles(directory="templates"), name="templates")


# HTTP route: when user opens http://localhost:8000/
@app.get("/")
async def get_homepage():
    # Return our external HTML file
    return FileResponse("templates/index.html")


# ------------------ WebSocket Chat with Usernames ------------------ #

# Dictionary to store active clients
# key   = WebSocket connection object
# value = username (string)
active_connections: dict[WebSocket, str] = {}


async def connect(websocket: WebSocket, username: str):
    """
    Accept a new WebSocket connection and store its username.
    """
    await websocket.accept()                 # Accept the handshake
    active_connections[websocket] = username  # Save connection + username


async def disconnect(websocket: WebSocket):
    """
    Remove a WebSocket connection when client disconnects.
    """
    # remove that client from active_connections if it exists
    if websocket in active_connections:
        del active_connections[websocket]


async def broadcast(message: dict):
    text_message = json.dumps(message)
    remove_list = []

    for connection in active_connections:
        try:
            await connection.send_text(text_message)
        except:
            remove_list.append(connection)

    # Remove bad connections
    for conn in remove_list:
        active_connections.remove(conn)



@app.websocket("/ws/chat")
async def chat(websocket: WebSocket):
    username = websocket.query_params.get("username")
    if not username:
        await websocket.close()
        return

    await connect(websocket, username)

    await broadcast({
        "type": "message",
        "username": "SYSTEM",
        "text": f"🟢 {username} joined"
    })

    try:
        while True:
            data = await websocket.receive_text()
            data = json.loads(data)

            # User sending a new message
            if data["type"] == "message":
                await broadcast({
                    "type": "message",
                    "username": username,
                    "text": data["text"]
                })

            # User deleting a message
            if data["type"] == "delete":
                await broadcast({
                    "type": "delete",
                    "msg_id": data["msg_id"]
                })

    except WebSocketDisconnect:
        await disconnect(websocket)
        await broadcast({
            "type": "message",
            "username": "SYSTEM",
            "text": f"🔴 {username} left"
        })
