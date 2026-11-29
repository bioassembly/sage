---
name: sage-git-commit
description: Prepare authorized commits or pushes, choose commit messages, and verify scoped staging and history.
---

Inspect instructions, branch/upstream, recent commit subjects, and the complete
working diff. Follow the commit format required by the user or repository. Use
Conventional Commits by default when the format is unspecified or optional. Use
an imperative subject with a lowercase type and optional scope, such as `feat: add
single-read analysis`, `fix(api): validate read ranges`, or `docs: update the
release guide`. Stage only the intended files or hunks. Inspect the staged diff
for generated state, credentials, private data, and unrelated changes. Run the
required checks before committing and report what ran.

Describe the concrete change and its purpose in the subject and, where useful,
the body. Respect existing user edits. A request to commit authorizes that commit;
a request to push authorizes the associated normal push. Verify the result and
remote branch afterward. Do not amend shared history, force-push, or change Git
identity/remotes as a routine workaround. Keep multiline messages in a file or a
structured argument to preserve literal content safely.
