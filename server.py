import os
import random
import socketio
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import uvicorn

sio = socketio.AsyncServer(async_mode='asgi', cors_allowed_origins='*')
app = FastAPI()
socket_app = socketio.ASGIApp(sio, app)

os.makedirs("static", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")

active_rooms = {}

@app.get("/")
async def index():
    return FileResponse("static/index.html")

@sio.event
async def disconnect(sid):
    room_to_delete = None
    for room, teacher_sid in active_rooms.items():
        if teacher_sid == sid:
            room_to_delete = room
            break
    if room_to_delete:
        del active_rooms[room_to_delete]
        await sio.emit("room-closed", room=room_to_delete)
    else:
        await sio.emit("student-disconnected", {"sid": sid})

@sio.event
async def create_room(sid):
    while True:
        code = str(random.randint(1000, 9999))
        if code not in active_rooms:
            break
    active_rooms[code] = sid
    await sio.enter_room(sid, code)
    await sio.emit("room-created", {"room": code}, to=sid)

@sio.event
async def join_student(sid, data):
    room = str(data.get("room", "")).strip()
    name = data.get("name", "학생").strip()

    if room not in active_rooms:
        await sio.emit("join-error", {"message": "존재하지 않는 접속 코드입니다. 다시 확인해주세요."}, to=sid)
        return

    await sio.enter_room(sid, room)
    teacher_sid = active_rooms[room]
    await sio.emit("join-success", {"room": room}, to=sid)
    await sio.emit("student-joined", {"sid": sid, "name": name}, to=teacher_sid)

@sio.event
async def signal(sid, data):
    target = data.get("target")
    await sio.emit("signal", {"sender": sid, "signal": data.get("signal")}, to=target)

@sio.event
async def change_quality(sid, data):
    target = data.get("target")
    quality = data.get("quality")
    await sio.emit("quality-command", {"quality": quality}, to=target)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(socket_app, host="0.0.0.0", port=port)