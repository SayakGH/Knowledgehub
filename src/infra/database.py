from langchain_community.chat_message_histories import (
    SQLChatMessageHistory
)
import sqlite3
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker,DeclarativeBase
from langgraph.checkpoint.sqlite import SqliteSaver
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]

DATABASE_DIR = BASE_DIR / "data" / "database"
DATABASE_DIR.mkdir(parents=True, exist_ok=True)


DB_PATH = DATABASE_DIR / "knowledgehub.db"

URL = f"sqlite:///{DB_PATH}"

DATABASE_URL = (
    f"sqlite+aiosqlite:///{DATABASE_DIR / 'chat_history.db'}"
)

def get_session_history(session_id: str):

    return SQLChatMessageHistory(
        session_id=session_id,
        connection=DATABASE_URL,
        table_name="chat_messages",
        async_mode=True
    )

async def get_all_messages(session_id: str):

    history = get_session_history(session_id)

    return await history.aget_messages()


async def clear_session_history(session_id: str):

    history = get_session_history(session_id)

    messages = await history.aget_messages()

    if not messages:
        return False

    await history.aclear()

    return True

engine  = create_engine(
    URL, connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

class Base(DeclarativeBase):
    pass

checkpoint_conn = sqlite3.connect("./data/database/knowledgehub.db",check_same_thread=False)

checkpointer = SqliteSaver(checkpoint_conn)