# GitHub repository setup

The project repository intentionally excludes the cloned upstream source trees. Workflows fetch their immutable revisions from `UPSTREAM_LOCK.json`. Keep the repo private as requested. Before the first push, configure Actions secrets and variables described in `README.md`. Do not add upstream checkouts, generated API config, certificates, provisioning profiles, or IPA output to Git.

The local repository is initialized on `main` and project files are staged, but no commit or remote exists. The connected GitHub identity lookup succeeded, but its accessible repository list is empty. The available GitHub connector has no create-repository or workflow-dispatch operation. `gh` CLI is absent. Thus private repository creation, initial push, dispatch, and log retrieval cannot be performed from this session.
