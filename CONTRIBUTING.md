# Contributing to Hermes Compass

For a suspected vulnerability, follow the [security policy](SECURITY.md) instead of opening a bug report or pull request.

For a planning bug, a small JSON request is often the best starting point. Include the command, expected result, actual result and Python version. Replace private facts, names and permissions with synthetic examples.

## Make a change

Start a branch from the latest `main`. Keep the change focused and explain which decision it helps the caller make. Add a regression test for a behavior change. For example, if a new observation invalidates a plan, test both the old and new snapshots.

Compass advises. It must not execute actions, issue permissions or turn predictions into evidence. Keep the standalone planner usable without Hermes, model access or a memory service.

## Check your work

From the repository root, use Python 3.10 or newer:

```sh
python3 -m unittest -v test_compass
```

For the full check, use Git, Bash and Docker. Review the Dockerfile and scripts before running an unfamiliar branch. Stage the changes you want to test and inspect `git diff --cached`: the verifier reads its Python, example and trial inputs from the Git index, not unstaged edits. The Dockerfile and verifier script themselves run from your working tree.

```sh
docker build -t hermes-compass-tests:0.23.6 - < Dockerfile
bash verify.sh
```

The build needs network access. The tests run offline in a disposable container. They check the planner, load the plugin in a temporary Hermes profile and replay the [recorded trials](FINDINGS.md). Some recorded proposals *should* fail; those results are part of the experiment. No API key or new model calls are needed.

## Open a pull request

Target `main`. Summarize the change, the checks you ran and their results. Name any check you could not run and why. CI runs the full verifier on pull requests and pushes to `main` because the CLI, plugin and trials share one planner.

Keep credentials, real profiles, raw conversations and private logs out of commits, issues and CI output. Preserve the original trial data, including failures. Label new observations separately from offline replays and distinguish model usage from monetary costs.

The project uses [GPL-3.0-or-later](LICENSE). Submit only material you have the right to contribute under that license.
