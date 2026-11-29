---
name: sage-repo-maintenance
description: Improve repository reproducibility, contributor documentation, CI, or release maintenance when requested.
---

Start from the actual install, run, test, update, and restore paths. Verify the
documented commands in an isolated environment where practical. Make runtime
requirements and maintained source locations discoverable. Keep secrets, machine
paths, caches, and generated outputs outside source control.
Match existing structure and licensing. Use `sage-git-commit` when maintenance
includes committing. Add CI for meaningful supported checks,
pin executable dependencies appropriately, and document how to review updates.
For repositories that publish research software, match citation metadata to the
release and verify that the linked artifact or permanent identifier resolves.
Check links, examples, configuration preservation, and failure recovery. Include
provenance for third-party material and distinguish modified adaptations from
upstream distributions. Do not invent release claims, benchmark improvements,
security guarantees, or badges. Add community templates only when they support
the requested collaboration workflow; avoid a generic documentation expansion.
