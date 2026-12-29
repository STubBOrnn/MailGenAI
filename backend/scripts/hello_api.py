"""Your first FastAPI app (Chapter 8). Not part of MailGenAI itself.

Run from the backend/ folder:   uvicorn scripts.hello_api:app --reload --port 8001
Then open http://localhost:8001/docs
"""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="Hello API")

notes: dict[int, str] = {}  # data kept in memory: lost when the server stops


class NoteIn(BaseModel):
    text: str = Field(min_length=1, max_length=200)


@app.get("/")
def home() -> dict:
    return {"message": "Hello from FastAPI"}


@app.get("/greet/{name}")
def greet(name: str, excited: bool = False) -> dict:
    ending = "!" if excited else "."
    return {"greeting": f"Hello, {name}{ending}"}


@app.post("/notes", status_code=201)
def create_note(note: NoteIn) -> dict:
    note_id = len(notes) + 1
    notes[note_id] = note.text
    return {"id": note_id, "text": note.text}


@app.get("/notes/{note_id}")
def read_note(note_id: int) -> dict:
    if note_id not in notes:
        raise HTTPException(status_code=404, detail="Note not found")
    return {"id": note_id, "text": notes[note_id]}
