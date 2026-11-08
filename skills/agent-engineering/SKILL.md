---
name: agent-engineering
description: Build sovereign AI agents using the 4-layer stack.
---

# Agent Engineering

## Core Philosophy
This skill governs the creation of **Sovereign AI Agents**—systems built on private hardware that are owned, not rented.

## The Four-Layer Stack
Every agent project must be engineered across these four layers.

1.  **Prompt Engineering (Layer 1):** The Interface. Optimizing input structure (Chain of Thought, structured output) so the model reasons correctly.
2.  **Context Engineering (Layer 2):** The Memory. Optimizing information flow (RAG, token budgeting) so the model sees the right facts.
3.  **Harness Engineering (Layer 3):** The Constraints. Rules files and verifiers that make the agent's output reliable.
4.  **Loop Engineering (Layer 4):** The Autonomy. Event-driven cycles that allow the agent to run and improve itself.

## Hardware Architecture
**The "Light-Heavy" Model:**
*   **The Client (Light):** Local device (e.g., MacBook Air) running the interface (formatting, Vault search, logs).
*   **The Server (Heavy):** Powerful GPU (e.g., DGX Spark) running the model via API.

## The Capstone Project: Sovereign Meta-Researcher
1.  **Prompt:** Build a "Remote Prompt Formatter" on the Client that sends structured requests to the Server.
2.  **Context:** Build a "Context Bridge" that uses local search to inject relevant Vault data into the Server's window.
3.  **Harness:** Implement a "Verifier Agent" on the Server that checks output against strict rules.
4.  **Loop:** Deploy as a scheduled Loop on the Server.

## Implementation Rules
*   **No Artsy Language:** Use strict technical terms (CoT, RAG, API routing). Avoid metaphors.
*   **Client-First:** Always build the interface on the Client first.
*   **Vault Integration:** Every phase must result in a knowledge artifact in the `Vault_01` Wiki.