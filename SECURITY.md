# Reporting a security issue

**Keep the details private.** Do not put a suspected vulnerability, a reproducer or a proposed fix in an issue, pull request, commit or CI log. This applies even during a private preview: repository history may later become public.

- On GitHub, open the repository’s **Security and quality** tab. If **Report a vulnerability** is available, use that private form. See [GitHub’s reporting instructions](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/report-privately).
- If the form is unavailable and you already have a private channel with the maintainer, use it to arrange the report.
- Otherwise, open an issue asking only **“How can I contact the maintainer privately about security?”** Do not identify the affected feature or include any technical details. Wait for a maintainer to confirm a private channel before sending the report.

## What to send privately

Include the Compass commit, Python version, operating system and, for plugin reports, the Hermes version. Describe the expected behavior, actual behavior and possible impact. Where possible, reproduce the problem using a minimal synthetic JSON request and a disposable profile. Remove credentials, personal data, private paths and session history.

## What a plan means

Compass checks a caller-supplied model. A valid plan does not prove that an action is authorized, safe or successful. Treat requests and returned labels as data, not commands. The caller must enforce permissions, verify observations and check real outcomes before relying on a plan.
