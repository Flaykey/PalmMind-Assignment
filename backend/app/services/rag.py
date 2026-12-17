from services.memory import redis_client
from google import genai
from services.vector_store import qdrant, COLLECTION_NAME
from services.embedding import embedding_model
import json
from dotenv import load_dotenv

load_dotenv()

client = genai.Client()


async def chat(session_id , message):
    question = message
    history = await redis_client.lrange(
        f"chat:{session_id}",
        -10,
        -1
    )

    history = [json.loads(message) for message in history]
    
    conversation = "\n".join(
    f"{message['role']}: {message['content']}" for message in history
    )
    if history:
        rewrite_prompt = f"""
        Rewrite the latest user question into a standalone question
        using the conversation history.

        Rules:
        1. Resolve references such as "it", "those", and "he".
        2. Preserve the original meaning.
        3. Do not answer the question.
        4. Do not add information that isn't in the conversation.
        5. If the question is already standalone, return it unchanged.
        6. Return only the rewritten question.

        Conversation history:
        {conversation}

        Latest user question:
        {question}
        """

        rewrite_response = await client.aio.models.generate_content(
            model="gemini-3.8-flash",
            contents=rewrite_prompt
        )

        search_query = (
                rewrite_response.text.strip()
                if rewrite_response.text
                else question
                )
    else:
        search_query = question
    query_vector = embedding_model.encode(
        [search_query],
        normalize_embeddings=True
        )[0]

    result = qdrant.query_points(
        collection_name=COLLECTION_NAME,
        query=query_vector.tolist(),
        limit = 5,
        with_payload=True
    )

    retrieved_chunks = []

    for points in result.points:
        retrieved_chunks.append({
            "text": points.payload["text"],
            "filename": points.payload["filename"],
            "page": points.payload["page"],
            "score": points.score
        })

    if not retrieved_chunks:
        context = "No relevant documents were retrieved."
    else:
        context = "Context:\n\n"
        for chunk in retrieved_chunks:
            context += f"Document: {chunk['filename']}\n"
            context += f"Page: {chunk['page']}\n"
            context += f"Relevant text: {chunk['text']}\n\n"
    prompt = f"""
            You are a helpful assistant answering questions using provided documents.

            Rules:
            1. Answer using the provided context.
            2. If the answer is not in the context, say you don't know.
            3. Do not invent information.
            4. Use conversation history to understand follow-up questions.
            5. Treat conversation history as conversational context, not factual evidence.
            6. Use retrieved documents as the source of truth for factual claims.

            Conversation history:
            {conversation}

            Retrieved document context:
            {context}

            Current user question:
            {question}

            """
    response = await client.aio.models.generate_content(
        model=  "gemini-3.8-flash",
        contents = prompt
    )
    await redis_client.rpush(
        f"chat:{session_id}",
        json.dumps({"role": "user", "content": question}),
        json.dumps({"role": "assistant", "content": response.text})
    )

    await redis_client.ltrim(
        f"chat:{session_id}",
        -10,
        -1
    )

    await redis_client.expire(
    f"chat:{session_id}",
    86400
    )


    return {
        "response": response.text
    }


