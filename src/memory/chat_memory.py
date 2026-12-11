from langchain_core.runnables.history import (
    RunnableWithMessageHistory
)

from src.infra.database import get_session_history


def add_memory_to_chain(chain):

    return RunnableWithMessageHistory(
        chain,
        get_session_history,
        input_messages_key="input",
        history_messages_key="history"
    )