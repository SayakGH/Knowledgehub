from src.infra.llm import get_llm
from src.prompts.chat_prompt import get_chat_prompt
from src.memory.chat_memory import add_memory_to_chain

llm = get_llm()

prompt = get_chat_prompt()

chain = prompt | llm

chain_with_history = add_memory_to_chain(chain)


async def generate_response(
    session_id: str,
    message: str
) -> str:

    response = await chain_with_history.ainvoke(
        {"input": message},
        config={
            "configurable": {
                "session_id": session_id
            }
        }
    )

    # Extract text from AI response
    return response.text()