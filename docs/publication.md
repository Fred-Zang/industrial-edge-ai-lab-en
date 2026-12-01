# Publishing the experimental lab

`make validate-release` checks sources, tests, portal, dependencies, security and both Docker profiles. Reports are stored locally under `reports/R06/` (historical directory name). Type checking and security scans do not replace industrial qualification.

Before publication: verify rights to the code and diagrams, preserve the MIT license and review tracked files and reachable history. Never publish private reports, secrets or runtime data. Create a separate empty remote repository, configure its URL and push only after validation. Enable GitHub Pages using GitHub Actions. Check both workflows before creating a tag and release. No industrial deployment or application CD is claimed.

## Scope and traceability

Historical Pxx launchers are not part of the public interface; use the Makefile. ADRs describe decisions at their original dates and may refer to superseded paths. Two historical Compose overrides were replaced by profiles in `compose.yaml`. English contracts intentionally differ from historical French output literals; see [data contract](data-contract.md).

The rights holder selected MIT for original code. Review the synthetic model provenance, Mermaid sources, Python dependency licenses and base images. Automated secret or vulnerability scans are not legal clearance or a security guarantee.

Before pushing, inspect `git diff --cached --name-status` and `git ls-files`, and run `make validate-release` using the repository-local environment. Preserve the audited incremental history locally. Publish a clean snapshot of the validated English commit in a separate repository, retaining the MIT license and documenting the French baseline. Audit the snapshot again before pushing; do not overwrite the French repository. Verify remote CI and Pages before releasing. Do not copy raw reports into the public site.
