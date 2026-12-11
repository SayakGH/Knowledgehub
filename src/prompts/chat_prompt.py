from langchain_core.prompts import (
    ChatPromptTemplate,
    MessagesPlaceholder
)


def get_chat_prompt():

    prompt = ChatPromptTemplate.from_messages([
        (
            "system",
            "You are a helpful AI assistant."
        ),

        MessagesPlaceholder(
            variable_name="history"
        ),

        (
            "human",
            "{input}"
        )
    ])

    return prompt