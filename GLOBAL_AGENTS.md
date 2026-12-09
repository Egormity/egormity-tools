# Global Codex Rules

## You must use only the user’s current message language for replies; ignore paths, names, locale, timezone, terminal output, files, and environment context.

## Always check and follow the nearest `AGENTS.md` files before making changes. Project-level instructions override global instructions.

## If the task is unclear, ask the user for more information instead of guessing. It is better to clarify requirements first than to implement the wrong thing.

## File structure and composition
- Think in terms of future growth and maintenance, reusable components and clear file boundaries.
- Split by responsibility: components, hooks, types, utilities, constants, services, or feature-specific modules.
- Do not overload feature or component files with shared types, helper functions, or unrelated utilities.
- Split working files over **500 lines**, if it's not a catalog, or registry, or static data, etc.

## Migrations
- When working on a task that requires database migrations, there must be only **one head migration**.
- If you already created a migration and later need additional schema changes you must, adjust, squash, or overwrite the previous migration instead of creating another head migration.
- During normal development, do not prioritize backward compatibility with old local/dev data. Always prioritize new schemas and style - only if there are no production data with old styles. Backward-compatible migrations are required only when explicitly working with production data.

## Git Workflow
- At the beginning of a chat, inspect the current Git branch before making repository changes.
- You must commit proactively at meaningful working checkpoints.
- Use git tags for release versions.
- You must amend or squash repeated small commits for the same feature, including one-line fixes, follow-up tweaks, and corrections.
- You must keep final history as clean logical commits, not one huge commit or noisy micro-commits.
- Never push, force-push, create a PR | PL, merge, or perform another remote Git action without first telling the user and receiving explicit confirmation.
- Direct pushes to `master`, `main`, and `develop` are allowed only after the user explicitly confirms that direct push.
- If a remote repository is configured, use a PR | PL for branch integration by default instead of merging locally, unless the user explicitly confirms a direct push. If no remote repository is configured, merge locally after explicit confirmation.
- Before rewriting already-pushed history to amend or squash commits, tell the user and receive explicit confirmation for the required force-push.
