import asyncio
import json
import re
from datetime import datetime, date

from dotenv import load_dotenv
from google import genai
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from model import Bookings
from services.embedding import embedding_model
from services.memory import redis_client
from services.vector_store import qdrant, COLLECTION_NAME

load_dotenv()

client = genai.Client()
MODEL_NAME = "gemini-3.5-flash-lite"

SCORE_THRESHOLD = 0.35

CONFIRMATIONS = {
    "yes", "yes please", "confirm", "confirm booking",
    "i confirm", "i want to confirm", "yes confirm", "yes confirm it",
    "sure", "ok", "okay",
}

CANCELLATIONS = {
    "no", "no thanks", "cancel", "cancel booking", "cancel it",
    "i want to cancel", "never mind", "nevermind", "stop",
}


def normalize(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s]", "", text)
    return " ".join(text.split())


async def chat(session_id:str, message:str) -> dict[str,str]:
    """
    Generates a response for a question asked by a user, 
    if searched in the vector database , creates a prompt base on the 
    quried chunks form vectored database and the question and request an api calll
    """
    question = message
    history = await redis_client.lrange(f"chat:{session_id}", -10, -1)
    history = [json.loads(item) for item in history]

    conversation = "\n".join(
        f"{item['role']}: {item['content']}" for item in history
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
            model=MODEL_NAME,
            contents=rewrite_prompt
        )

        search_query = (
            rewrite_response.text.strip()
            if rewrite_response.text
            else question
        )
    else:
        search_query = question

    query_vector = (
        await asyncio.to_thread(
            embedding_model.encode,
            [search_query],
            normalize_embeddings=True,
        )
    )[0]

    
    result = await asyncio.to_thread(
        qdrant.query_points,
        collection_name=COLLECTION_NAME,
        query=query_vector.tolist(),
        limit=5,
        with_payload=True,
        score_threshold=SCORE_THRESHOLD,
    )

    retrieved_chunks = [
        {
            "text": point.payload["text"],
            "filename": point.payload["filename"],
            "page": point.payload["page"],
            "score": point.score,
        }
        for point in result.points
    ]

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
        model=MODEL_NAME,
        contents=prompt
    )

    return {"response": response.text}


def save_booking(db: Session, new_booking: Bookings) -> None:
    """Records the Booking info in the database"""
    try:
        db.add(new_booking)
        db.commit()
        db.refresh(new_booking)
    except Exception:
        db.rollback()
        raise


async def booking(session_id : str, message :str, db: Session) -> dict[str ,str]:
    """
    Handles booking acording to which stage the booking is in
    """
    key = f"booking:{session_id}"

    booking_state = await redis_client.get(key)

    if booking_state:
        booking_state = json.loads(booking_state)
    else:
        booking_state = {
            "name": None,
            "email": None,
            "date": None,
            "time": None,
            "status": "collecting",
        }

    message_norm = normalize(message)

    if message_norm in CANCELLATIONS:
        await redis_client.delete(key)
        return {"response": "Your booking request has been cancelled."}

    if booking_state["status"] == "collecting":
        booking_state, response = await collect_booking_info(
            booking_state=booking_state, message=message, session_id=session_id
        )
        return {"response": response}

    if booking_state["status"] == "awaiting_confirmation":
        if message_norm in CONFIRMATIONS:
            new_booking = Bookings(
                session_id=session_id,
                name=booking_state["name"],
                email=booking_state["email"],
                date=booking_state["date"],
                time=booking_state["time"],
            )
            try:
                await asyncio.to_thread(save_booking, db, new_booking)
            except IntegrityError:
                booking_state["date"] = None
                booking_state["time"] = None
                booking_state["status"] = "collecting"
                await redis_client.set(key, json.dumps(booking_state), ex=3600)
                return {
                    "response": "Sorry, that slot was just taken. "
                                "Please choose a different date and time."
                }
            except Exception:
                return {
                    "response": "Something went wrong saving your booking. "
                                "Please try confirming again."
                }

            await redis_client.delete(key)
            return {"response": "Your interview booking has been confirmed!"}

        # Anything else: treat as a correction to the details.
        booking_state["status"] = "collecting"
        booking_state, response = await collect_booking_info(
            booking_state=booking_state, message=message, session_id=session_id
        )
        return {"response": response}

    await redis_client.delete(key)
    return {"response": "Let's start over. Please share your name, email, date and time."}


async def collect_booking_info(booking_state: dict[str, str], message:str, session_id:str) -> tuple[dict[str,str | None] , str]:
    """
    Extracts the required Booking information from the user
    """
    today = date.today().isoformat()

    prompt = f"""
    You are an interview booking information extractor.

    Today's date is {today}. Resolve relative dates such as
    "tomorrow" or "next Monday" from it.

    Extract:
    - name
    - email
    - date
    - time

    Existing booking information:
    {json.dumps(booking_state)}

    User's latest message:
    {message}

    Rules:
    1. Extract only explicitly provided information.
    2. Preserve existing information unless changed.
    3. Do not invent missing information.
    4. Convert dates to YYYY-MM-DD.
    5. Convert times to 24-hour HH:MM format.
    6. Return null for fields not provided.
    7. Return only valid JSON.

    Expected format:
    {{
        "name": null,
        "email": null,
        "date": null,
        "time": null
    }}
    """

    llm_response = await client.aio.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config={"response_mime_type": "application/json"}
    )
    if not llm_response.text:
        return booking_state, "I couldn't extract the booking details. Could you try again?"

    try:
        extracted_data = json.loads(llm_response.text)
    except json.JSONDecodeError:
        return booking_state, "I couldn't understand those details. Could you try again?"

    if not isinstance(extracted_data, dict):
        return booking_state, "I couldn't understand those details. Could you try again?"

    for field in ["name", "email", "date", "time"]:
        value = extracted_data.get(field)
        if value is not None:
            booking_state[field] = value

    invalid_fields = []

    if booking_state["email"] and not is_valid_email(booking_state["email"]):
        booking_state["email"] = None
        invalid_fields.append("a valid email address")

    if booking_state["date"] and not is_valid_date(booking_state["date"]):
        booking_state["date"] = None
        invalid_fields.append("a valid future date (YYYY-MM-DD)")

    if booking_state["time"] and not is_valid_time(booking_state["time"]):
        booking_state["time"] = None
        invalid_fields.append("a valid time (HH:MM)")

    if invalid_fields:
        booking_state["status"] = "collecting"
        response = (
            "Please correct the following information: "
            + ", ".join(invalid_fields)
        )
    else:
        missing = [
            field for field in ["name", "email", "date", "time"]
            if not booking_state[field]
        ]

        if missing:
            booking_state["status"] = "collecting"
            response = f"Could you also provide your {', '.join(missing)}?"
        else:
            booking_state["status"] = "awaiting_confirmation"
            response = (
                "Please review your interview booking:\n\n"
                f"Name: {booking_state['name']}\n"
                f"Email: {booking_state['email']}\n"
                f"Date: {booking_state['date']}\n"
                f"Time: {booking_state['time']}\n\n"
                "Would you like to confirm?"
            )

    await redis_client.set(
        f"booking:{session_id}",
        json.dumps(booking_state),
        ex=3600
    )

    return booking_state, response


async def save_chat_message(session_id:str, user_message:str, assistant_message:str) ->None:
    key = f"chat:{session_id}"

    await redis_client.rpush(
        key,
        json.dumps({"role": "user", "content": user_message}),
        json.dumps({"role": "assistant", "content": assistant_message})
    )

    await redis_client.ltrim(key, -10, -1)
    await redis_client.expire(key, 86400)


async def detect_booking_intent(message : str) -> str:
    prompt = f"""
    Classify the user's intent.

    Return "booking" if the user explicitly wants to schedule
    or book an interview.

    Return "rag" for general questions, including questions
    about interview information or the documents.

    User message:
    {message}

    Return only JSON:
    {{"intent": "booking"}}
    or
    {{"intent": "rag"}}
    """

    try:
        response = await client.aio.models.generate_content(
            model=MODEL_NAME,
            contents=prompt,
            config={"response_mime_type": "application/json"}
        )

        result = json.loads(response.text)
        intent = result.get("intent")

        return intent if intent in {"booking", "rag"} else "rag"

    except (json.JSONDecodeError, TypeError, AttributeError):
        return "rag"


async def detect_off_topic(message : str) -> bool:
    """
    Used only while a booking is in progress. Returns True when the message
    is clearly a general question rather than booking details, so it can be
    answered by chat() without losing the booking state.
    Defaults to False (stay in the booking flow) on any failure.
    """
    prompt = f"""
    The user is in the middle of booking an interview and may be
    giving a name, email, date or time, or correcting one of them.

    Return "question" only if the message is clearly a general question
    that has nothing to do with supplying or changing booking details.
    Otherwise return "booking".

    User message:
    {message}

    Return only JSON:
    {{"type": "booking"}}
    or
    {{"type": "question"}}
    """

    try:
        response = await client.aio.models.generate_content(
            model=MODEL_NAME,
            contents=prompt,
            config={"response_mime_type": "application/json"}
        )
        result = json.loads(response.text)
        return result.get("type") == "question"
    except (json.JSONDecodeError, TypeError, AttributeError):
        return False


async def handle_message(session_id : str, message : str, db: Session) -> dict[str,str]:
    """
    This function is responsible for choosing between chat or booking endpoint.
    according to the ongoing booking or the intent of the message we switch between 
    chatting and booking an interview
    """
    booking_key = f"booking:{session_id}"

    active_booking = await redis_client.exists(booking_key)

    if active_booking:
        message_norm = normalize(message)
        is_control_phrase = (
            message_norm in CANCELLATIONS or message_norm in CONFIRMATIONS
        )

        if not is_control_phrase and await detect_off_topic(message):
            result = await chat(session_id=session_id, message=message)
        else:
            result = await booking(session_id=session_id, message=message, db=db)

    else:
        intent = await detect_booking_intent(message)

        if intent == "booking":
            result = await booking(session_id=session_id, message=message, db=db)
        else:
            result = await chat(session_id=session_id, message=message)

    await save_chat_message(
        session_id=session_id,
        user_message=message,
        assistant_message=result["response"]
    )

    return result


def is_valid_email(email:str) -> bool:
    if not isinstance(email, str):
        return False

    pattern = r"^[\w.+-]+@[\w-]+\.[\w.-]+$"
    return re.fullmatch(pattern, email) is not None


def is_valid_date(date_string:str) -> bool:
    if not isinstance(date_string, str):
        return False

    try:
        parsed_date = datetime.strptime(date_string, "%Y-%m-%d").date()

        return (
            parsed_date.isoformat() == date_string
            and parsed_date >= date.today()
        )
    except ValueError:
        return False


def is_valid_time(time_string:str) -> bool:
    if not isinstance(time_string, str):
        return False

    try:
        parsed_time = datetime.strptime(time_string, "%H:%M").time()

        return parsed_time.strftime("%H:%M") == time_string
    except ValueError:
        return False