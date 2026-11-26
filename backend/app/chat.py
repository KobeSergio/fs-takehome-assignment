"""Chat domain logic: request validation models, LLM chain, and the deterministic fallback reply."""
import logging
from decimal import Decimal
from typing import Annotated, Literal

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.config import settings
from app.schemas import Money

log = logging.getLogger("app.chat")

MAX_MESSAGES = 20
MAX_CONTENT = 2000


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_CONTENT)]


class ChatRequest(BaseModel):
    messages: Annotated[list[ChatMessage], Field(min_length=1, max_length=MAX_MESSAGES)]

    @model_validator(mode="after")
    def last_is_user(self):
        if self.messages[-1].role != "user":
            raise ValueError("the last message must be from the user")
        return self


class ChatProduct(BaseModel):
    id: int
    name: str
    generic_name: str
    category: str
    requires_prescription: bool
    in_stock_units: int
    cheapest_price: Money


class ChatResponse(BaseModel):
    reply: str
    products: list[ChatProduct]
    mode: Literal["llm", "retrieval_only"]


SYSTEM_PROMPT = """You are a pharmacy catalog assistant. Recommend products using ONLY the retrieved products below.

Rules:
- Mention only products from the list; never invent products, prices or stock.
- Keep the answer short (a few sentences). Name the best matches and why they fit.
- If a product says "Prescription only", state clearly that it requires a prescription.
- Never give dosing, dose-adjustment or treatment-duration advice, even if asked.
- For any medical decision, suggest consulting a pharmacist or physician.
- If no product fits the question, say so briefly.

Retrieved products:
{context}"""

prompt = ChatPromptTemplate.from_messages([("system", SYSTEM_PROMPT), ("placeholder", "{history}")])


def format_context(products: list[ChatProduct], descriptions: dict[int, str]) -> str:
    lines = []
    for p in products:
        rx = "Prescription only" if p.requires_prescription else "Over the counter"
        lines.append(
            f"- {p.name} (generic: {p.generic_name}; category: {p.category}; {rx}; "
            f"from {p.cheapest_price:.2f}; {p.in_stock_units} units in stock): {descriptions.get(p.id, '')}"
        )
    return "\n".join(lines)


def fallback_reply(products: list[ChatProduct]) -> str:
    if not products:
        return "I couldn't find any matching products that are currently in stock."
    lines = ["Here are the closest matches currently in stock:"]
    for p in products:
        rx = " (requires a prescription)" if p.requires_prescription else ""
        lines.append(f"- {p.name} [{p.category}]{rx}, from {Decimal(p.cheapest_price):.2f}")
    lines.append("Please consult a pharmacist or physician before choosing a medicine.")
    return "\n".join(lines)


def trim_history(messages: list[ChatMessage]) -> list[ChatMessage]:
    """Newest messages that fit both the message-count and total-character caps; starts with a user turn.

    The last (user) message is always kept: it is at most MAX_CONTENT chars, below the total cap.
    """
    kept: list[ChatMessage] = []
    total = 0
    for m in reversed(messages[-settings.chat_history_max_messages :]):
        if kept and total + len(m.content) > settings.chat_history_max_chars:
            break
        kept.append(m)
        total += len(m.content)
    kept.reverse()
    while kept[0].role != "user":  # the conversation sent to the model must open with a user turn
        kept.pop(0)
    return kept


def build_chain():
    from langchain_anthropic import ChatAnthropic

    model = ChatAnthropic(
        model=settings.chat_model,
        api_key=settings.anthropic_api_key,
        max_tokens=settings.chat_max_tokens,
        timeout=30,
        max_retries=1,
    )
    return prompt | model | StrOutputParser()


async def llm_reply(messages: list[ChatMessage], products: list[ChatProduct], descriptions: dict[int, str]) -> str:
    """Generate the grounded reply. Raises on any failure; the caller falls back."""
    chain = build_chain()
    history = [(m.role, m.content) for m in messages]
    return await chain.ainvoke({"context": format_context(products, descriptions), "history": history})
