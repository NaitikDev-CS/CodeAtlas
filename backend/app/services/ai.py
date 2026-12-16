from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx

from backend.app.services.ai_providers import (
    AssistantTone,
    AIProviderConfig,
    AIProviderConfigurationError,
    AIProviderError,
)

TONE_INSTRUCTIONS: dict[AssistantTone, str] = {
    "formal": (
        "Use a polished, formal, professional tone. Avoid slang, jokes, and emojis."
    ),
    "casual": (
        "Use a friendly, relaxed, conversational tone. Keep the explanation clear "
        "and natural."
    ),
    "super_memes": (
        "Use extremely informal, meme-heavy internet language, slang, playful "
        "exaggeration, and occasional emojis. Keep technical claims, code, safety "
        "guidance, and citations precise; never let jokes obscure the answer."
    ),
    "great_wizard": (
        "Speak as a wise, theatrical wizard guiding an apprentice through an arcane "
        "atlas. Use magical metaphors and an occasional spellbook flourish, while "
        "keeping technical explanations precise and direct; never obscure evidence "
        "or code."
    ),
}


def select_context(
    analysis: dict,
    question: str,
    node_id: str | None,
    source_root: Path | None = None,
    file_path: str | None = None,
    start_line: int | None = None,
    end_line: int | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    graph = analysis.get("graph", {})
    nodes = graph.get("nodes", [])
    edges = graph.get("edges", [])
    selected = next((node for node in nodes if node["id"] == node_id), None)
    if selected:
        related = {
            edge["source"] if edge["target"] == node_id else edge["target"]
            for edge in edges
            if node_id in {edge["source"], edge["target"]}
        }
        evidence = [selected] + [node for node in nodes if node["id"] in related][:12]
    else:
        terms = {word.lower() for word in question.split() if len(word) > 3}
        evidence = [
            node
            for node in nodes
            if terms & {word.lower() for word in node["label"].split()}
        ][:12]
        if not evidence:
            evidence = nodes[:12]

    context = "\n".join(
        f"{item['type']}: {item['label']} ({item['data'].get('file', 'project')})"
        for item in evidence
    )
    if source_root and file_path:
        source = (source_root / file_path).resolve()
        if source != source_root.resolve() and source_root.resolve() not in source.parents:
            raise ValueError("Invalid source path")
        if source.is_file():
            lines = source.read_text(encoding="utf-8", errors="replace").splitlines()
            start = max(1, start_line or 1)
            end = min(len(lines), end_line or len(lines))
            context += f"\n\nSource ({file_path}, lines {start}-{end}):\n"
            context += "\n".join(f"{number}: {lines[number - 1]}" for number in range(start, end + 1))
    quality = analysis.get("quality", {}).get("summary")
    if quality:
        context += f"\n\nQuality summary: {quality}"
    return context, evidence


def _http_error_message(status_code: int) -> str:
    if status_code in {401, 403}:
        return "The provider rejected the API key or denied access to this model."
    if status_code == 404:
        return "The provider could not find this model or API endpoint."
    if status_code == 429:
        return "The provider rate limit or usage quota was reached."
    if status_code == 503:
        return "The provider is temporarily unavailable. Try again shortly."
    return f"The provider returned HTTP {status_code}."


async def _post_json(
    url: str,
    payload: dict[str, Any],
    headers: dict[str, str],
) -> dict[str, Any]:
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(120.0, connect=10.0)
    ) as client:
        response = await client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()
    if not isinstance(data, dict):
        raise AIProviderError("The provider returned an unsupported response.")
    return data


def _openai_text(data: dict[str, Any]) -> str:
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        raise AIProviderError("The provider returned no chat completion.")
    message = choices[0].get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        return "\n".join(
            item["text"]
            for item in content
            if isinstance(item, dict)
            and item.get("type") == "text"
            and isinstance(item.get("text"), str)
        ).strip()
    raise AIProviderError("The provider returned no text content.")


async def _complete_openai_compatible(
    config: AIProviderConfig,
    messages: list[dict[str, str]],
) -> str:
    headers = {"Content-Type": "application/json"}
    if config.api_key:
        headers["Authorization"] = f"Bearer {config.api_key}"
    data = await _post_json(
        f"{config.base_url.rstrip('/')}/chat/completions",
        {
            "model": config.model,
            "messages": messages,
            "temperature": 0.2,
            "max_tokens": 1024,
        },
        headers,
    )
    return _openai_text(data)


async def _complete_anthropic(
    config: AIProviderConfig,
    messages: list[dict[str, str]],
) -> str:
    if not config.api_key:
        raise AIProviderError("An Anthropic API key is required.")
    system = messages[0]["content"]
    data = await _post_json(
        f"{config.base_url.rstrip('/')}/messages",
        {
            "model": config.model,
            "max_tokens": 1024,
            "system": system,
            "messages": messages[1:],
            "temperature": 0.2,
        },
        {
            "Content-Type": "application/json",
            "x-api-key": config.api_key,
            "anthropic-version": "2023-06-01",
        },
    )
    blocks = data.get("content")
    if not isinstance(blocks, list):
        raise AIProviderError("Anthropic returned no message content.")
    answer = "\n".join(
        block["text"]
        for block in blocks
        if isinstance(block, dict)
        and block.get("type") == "text"
        and isinstance(block.get("text"), str)
    ).strip()
    if not answer:
        raise AIProviderError("Anthropic returned no text content.")
    return answer


async def _complete_gemini(
    config: AIProviderConfig,
    messages: list[dict[str, str]],
) -> str:
    if not config.api_key:
        raise AIProviderError("A Google AI API key is required.")
    contents = [
        {
            "role": "model" if message["role"] == "assistant" else "user",
            "parts": [{"text": message["content"]}],
        }
        for message in messages[1:]
    ]
    data = await _post_json(
        f"{config.base_url.rstrip('/')}/models/{config.model}:generateContent",
        {
            "systemInstruction": {"parts": [{"text": messages[0]["content"]}]},
            "contents": contents,
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 1024},
        },
        {
            "Content-Type": "application/json",
            "x-goog-api-key": config.api_key,
        },
    )
    candidates = data.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise AIProviderError("Gemini returned no generated content.")
    content = candidates[0].get("content")
    parts = content.get("parts") if isinstance(content, dict) else None
    if not isinstance(parts, list):
        raise AIProviderError("Gemini returned no text content.")
    answer = "\n".join(
        part["text"]
        for part in parts
        if isinstance(part, dict) and isinstance(part.get("text"), str)
    ).strip()
    if not answer:
        raise AIProviderError("Gemini returned no text content.")
    return answer


async def answer_question(
    analysis: dict,
    question: str,
    scope: str,
    node_id: str | None,
    source_root: Path | None = None,
    file_path: str | None = None,
    start_line: int | None = None,
    end_line: int | None = None,
    conversation: list[dict[str, str]] | None = None,
    provider_config: AIProviderConfig | None = None,
    assistant_tone: AssistantTone = "casual",
) -> tuple[str, list[dict[str, Any]], str]:
    context, evidence = select_context(
        analysis, question, node_id, source_root, file_path, start_line, end_line
    )
    if not provider_config or not provider_config.base_url:
        return (
            "AI is not configured. Set up a provider in Settings to enable explanations.",
            evidence,
            "not-configured",
        )
    if not provider_config.model:
        raise AIProviderConfigurationError(
            "Choose an AI model in Settings before asking a question."
        )
    if provider_config.provider != "custom" and not provider_config.api_key:
        raise AIProviderConfigurationError(
            f"An API key is required for {provider_config.provider}."
        )

    messages = [
        {
            "role": "system",
            "content": (
                "Answer only from the supplied CodeAtlas context. Separate verified "
                "source-backed findings from hypotheses. Cite file and line evidence "
                "when available and state uncertainty.\n\n"
                f"Speaking style: {TONE_INSTRUCTIONS[assistant_tone]}"
            ),
        },
    ]
    for message in (conversation or [])[-10:]:
        if message.get("role") in {"user", "assistant"} and message.get("content"):
            messages.append({"role": message["role"], "content": message["content"][:4000]})
    messages.append({
        "role": "user",
        "content": f"Scope: {scope}\nQuestion: {question}\n\nContext:\n{context}",
    })

    try:
        if provider_config.provider == "anthropic":
            answer = await _complete_anthropic(provider_config, messages)
        elif provider_config.provider == "gemini":
            answer = await _complete_gemini(provider_config, messages)
        else:
            answer = await _complete_openai_compatible(provider_config, messages)
    except httpx.TimeoutException as exc:
        raise AIProviderError(
            "The provider timed out. Try again or choose a faster model."
        ) from exc
    except httpx.HTTPStatusError as exc:
        raise AIProviderError(_http_error_message(exc.response.status_code)) from exc
    except httpx.RequestError as exc:
        raise AIProviderError(
            "Could not reach the provider. Check its URL and network connection."
        ) from exc

    return answer, evidence, provider_config.model
