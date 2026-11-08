# The Four-Layer Stack

This is the standard framework for building modern AI agents (2024–2026). Each layer adds complexity and reliability.

## 1. Prompt Engineering (The Interface)
Optimizing the **Input**.
*   **Techniques:** Chain of Thought (CoT), Few-Shot Prompting, Structured Output (JSON/XML).
*   **Goal:** Force the model to "show its work" so it doesn't hallucinate when it runs out of "brain power."

## 2. Context Engineering (The Memory)
Optimizing the **Information Flow**.
*   **Techniques:** RAG (Retrieval-Augmented Generation), Semantic Search, Token Budgeting.
*   **Goal:** Curate the "Context Window" so the model sees only the most relevant facts, not the whole internet.

## 3. Harness Engineering (The Constraints)
Optimizing the **Reliability**.
*   **Techniques:** Rules Files (AGENTS.md), Quality Gates, Verifiers.
*   **Goal:** Move away from "hoping the AI gets it right" to "forcing the AI to validate itself."

## 4. Loop Engineering (The Autonomy)
Optimizing the **Cycle**.
*   **Techniques:** Agent Loops, Hill-Climbing, Traces.
*   **Goal:** Automating the "busy work" so the system runs 24/7 and improves its own prompts over time.

## Hardware Pattern: "Light-Heavy"
*   **Client (Light):** Local interface (e.g., Mac Air) for formatting and display.
*   **Server (Heavy):** Remote compute (e.g., DGX Spark) for heavy reasoning and model execution.