import json
from time import perf_counter
from typing import Any

from .ollama import OllamaClient, OllamaInference
from .tools import (
    MAX_TOOL_ROUNDS,
    TOOL_SYSTEM_PROMPT,
    execute_tool,
    ollama_tool_definitions,
    public_tool_definitions,
)


def _sum_metric(rounds: list[OllamaInference], field: str) -> int | float | None:
    values = [getattr(result, field) for result in rounds if getattr(result, field) is not None]
    return sum(values) if values else None


async def run_function_calling(
    client: OllamaClient,
    model: str,
    question: str,
    options: dict[str, float | int],
    system_prompt: str = TOOL_SYSTEM_PROMPT,
) -> dict[str, Any]:
    started_at = perf_counter()
    tools_sent = ollama_tool_definitions()
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": question},
    ]
    tool_events: list[dict[str, Any]] = []
    model_results: list[OllamaInference] = []
    model_rounds = 0
    tool_rounds = 0
    final_response: str | None = None
    status = "completed_without_tool"

    while True:
        inference = await client.chat(model, messages, options=options, tools=tools_sent)
        model_results.append(inference)
        model_rounds += 1

        if not inference.tool_calls:
            final_response = inference.response
            status = "completed" if tool_events else "completed_without_tool"
            break

        if tool_rounds >= MAX_TOOL_ROUNDS:
            status = "max_tool_rounds"
            break

        assistant_tool_calls = []
        for call in inference.tool_calls:
            serialized_call: dict[str, Any] = {
                "function": {"name": call.name, "arguments": call.arguments}
            }
            if call.call_id is not None:
                serialized_call["id"] = call.call_id
            assistant_tool_calls.append(serialized_call)
        messages.append({"role": "assistant", "content": "", "tool_calls": assistant_tool_calls})

        for call in inference.tool_calls:
            event = execute_tool(call.name, call.arguments)
            event["call_id"] = call.call_id
            tool_events.append(event)
            tool_result = {
                "validation_status": event["validation_status"],
                "validation_errors": event["validation_errors"],
                "result": event["result"],
            }
            messages.append(
                {
                    "role": "tool",
                    "tool_name": call.name,
                    "content": json.dumps(tool_result, ensure_ascii=False),
                }
            )

        tool_rounds += 1

    prompt_tokens = _sum_metric(model_results, "prompt_tokens")
    completion_tokens = _sum_metric(model_results, "completion_tokens")
    total_tokens = (
        prompt_tokens + completion_tokens
        if prompt_tokens is not None and completion_tokens is not None
        else None
    )
    duration_ns = _sum_metric(model_results, "total_duration_ns")
    return {
        "question": question,
        "system_prompt": system_prompt,
        "tool_definitions": public_tool_definitions(),
        "tools_sent": tools_sent,
        "tool_events": tool_events,
        "final_messages": messages,
        "model": model,
        "response": final_response,
        "status": status,
        "model_rounds": model_rounds,
        "metrics": {
            "latency_ms": round((perf_counter() - started_at) * 1000, 2),
            "ollama_duration_ms": round(duration_ns / 1_000_000, 2) if duration_ns is not None else None,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
        },
    }
