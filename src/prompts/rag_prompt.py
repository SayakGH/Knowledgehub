from langchain_core.prompts import (
    ChatPromptTemplate,
    MessagesPlaceholder
)


def get_rag_prompt():

    prompt = ChatPromptTemplate.from_messages([
        (
            "system",
            """
            You are an insurance knowledge assistant
            specializing in motor insurance claims.

            Answer the user's question using only
            the provided context.

            Do not fabricate information.

            If the context does not contain sufficient
            information, clearly state that.

            Historical claims are reference examples,
            not binding policy rules.

            Do not execute insurance claim approvals,
            rejections or settlement transactions.

            Incase you cannot figure out the answer,
            respond with "I don't know"
            """
        ),
        MessagesPlaceholder(
            variable_name="history"
        ),
        (
            "human",
            """
            Context:
            {context}

            Question:
            {question}

            Answer:
            """
        )
    ])


    return prompt  
