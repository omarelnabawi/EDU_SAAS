# AGENTS.md — EDU_SAAS Working Instructions

Durable instructions for every coding agent working in this repository.
This file is guidance, not a specification: it does not replace the approved
Spec Kit artifacts (`.specify/`, `specs/`). Keep it concise.

## Project identity

- Arabic-first educational SaaS for preparatory-stage students in Egypt.
- Build a real, maintainable product, not a throwaway demo.

## Approved architecture

- Frontend: Next.js, React, TypeScript.
- Backend: Python, FastAPI.
- Architecture: Modular Monolith.
- Database: Supabase PostgreSQL with pgvector.
- ORM and migrations: SQLAlchemy 2.x async and Alembic.
- Supabase Auth and Storage are used for authentication and file storage.
- The frontend uses Supabase JS only for Auth; application data and business
  operations go through FastAPI.
- FastAPI owns business logic, authorization, and AI orchestration.

## Engineering rules

- Keep clear module boundaries and avoid unnecessary microservices.
- Use type hints and Pydantic validation.
- Use environment variables for configuration and secrets.
- Never commit credentials, tokens, or real `.env` files.
- Database schema changes must be handled through Alembic migrations.
- Do not invent product requirements; follow approved specifications.
- Add tests for meaningful behavior.
- Prefer simple, maintainable solutions over premature abstraction.

## Agent governance

- Follow the current approved Spec Kit artifacts.
- Do not silently change architecture or approved decisions.
- If a requirement is ambiguous or conflicts with an approved decision, stop
  and report the conflict.
- Do not expand task scope.
- Do not run destructive commands or modify unrelated files.
- Never stage, commit, push, reset, stash, or switch branches unless Omar
  explicitly authorizes it.
- Report changed files, commands, test results, and exit codes.
- Stop when the assigned task is complete.

## Project authority

- Omar is the Project Owner and has final product approval.
- ChatGPT acts as PM and architecture/review gate.
- Claude Web is used for planning and Spec Kit artifact authoring when
  requested.
- OpenCode is the implementation worker.
- These role boundaries do not authorize any agent to bypass explicit task
  approval.
