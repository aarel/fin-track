# Repository Guidelines

## Project Structure & Module Organization
- Keep all executable code under a dedicated directory such as `src/` (or `app/` once a language is chosen); namespace tests under `tests/` and supporting docs under `docs/`.
- Assets such as configuration templates or mock data belong in `config/` or `data/`, and tooling scripts should live in `scripts/` or `bin/` to avoid cluttering the root.
- Update this guide whenever you add a new subsystem so contributors instantly know where to look.

## Build, Test, and Development Commands
- Record new automation as soon as it exists; for example, a JavaScript stack would document `npm install` (install deps), `npm run build` (produce distributable bundle), and `npm test` (run unit/spec suites).
- If the project later gains a `Makefile` or other driver, expose `make lint`, `make fmt`, or `make ci` targets that wrap the low-level commands and document their purpose here.
- Before sharing your branch, run the full suite of scripted commands so reviewers can reproduce your results with the same invocation.

## Coding Style & Naming Conventions
- Agree on a dominant language style (e.g., 2-space indent for JavaScript, 4-space for Python) and apply it throughout; configure a formatter (Prettier, Black, etc.) and check `package.json` or tooling config before submitting changes.
- Name files and modules to reflect their responsibility (`budget-report.js`, `transaction_store.py`), keep directory names lowercase, and prefer camelCase for functions/variables in JS or snake_case in Python.
- Keep new lint rules documented here so everyone can run the same checks locally.

## Testing Guidelines
- Place automated tests next to the code they verify inside `tests/` or `<feature>/__tests__/`; prefer descriptive test names such as `test_imported_transactions` or `TransactionProcessor.spec.ts`.
- Execute the relevant test command (e.g., `npm test`, `python -m pytest`) before pushing and mention any skipped cases in the PR description.
- If coverage thresholds are added later, call them out here so the CI gate matches local expectations.

## Commit & Pull Request Guidelines
- Adopt a concise commit summary like `feat: add balance cache` or `fix: handle missing rates`; longer explanations go in the body and list any breaking changes.
- Every PR should include a short description, link to the related issue if available, and note whether manual testing was performed; attach screenshots/recordings when UI changes occur.
- Update documentation (this file included) alongside functional changes so onboarding remains frictionless.
