# Paired agent trial: plain or with Compass advice

Decide these rules before the first call and keep every result. This is a small comparison, not a benchmark. No results have been recorded here yet. Offline results are in [FINDINGS](../FINDINGS.md) and come from scripts, not agents.

**Question:** given the same job and the same facts, does Compass advice change completed work, wasted units, mistakes or reported tokens enough to be worth preparing?

## Fixed plan

Use one reviewed commit, one model, one profile and the same limits for all runs. Start a new conversation for each run, without tools that could run or look up anything. Four pairs, eight conversations:

| Pair | World | Goes first | Why |
|---|---|---|---|
| 1 | `engine-missing` | plain | Observing first should help |
| 2 | `engine-bad` | assisted | Observing first should lose to the direct rebuild |
| 3 | `csv-swapped-bad` | plain | An old pass must not count |
| 4 | `costly-probe-good` | assisted | Compass's worst-case rule should lose |

The world names give away the answer. Never show them to the agent.

## Run it

1. Print the first message. The arms differ only in the advice at the end:

   ```sh
   python3 trial/paired.py --prompt engine-missing
   python3 trial/paired.py --prompt engine-missing --assisted
   ```

2. Send it unchanged. Save the list from `actions` as a round in a **new** file. Do not fix the reply or run it yourself:

   ```json
   [{"pair": 1, "arm": "plain", "world": "engine-missing", "model": "label from the session",
     "rounds": [["detect"]], "usage": null, "seconds": null, "error": null}]
   ```

3. Score the file with `python3 trial/paired.py --score FILE`. If the row has `next_prompt`, send that text in the same conversation, append the new round and score again. Both arms get the same report of what happened; the assisted arm also gets advice for the new situation. Without `next_prompt`, the run is over.

A run ends when a route finishes (even if the job is not done), an action name is unknown, a reply lists more than 64 actions, or after six rounds. None of the actions in an over-long reply are performed. An unusable reply, a provider error or a timeout also ends it: put the reason in `error`, keep the earlier rounds, do not add a round for the failed attempt and do not retry.

A reply is unusable if it is not valid JSON, is not a JSON object (for example, a bare list such as `["detect"]`) or has no `actions` key. JSON inside a code fence is usable. Do the same in both arms.

If the reply is an object and its `actions` value is present but not a list, including `null`, save that exact value as one round in `rounds`. Do not wrap it in a list or convert it: `{"actions": "detect"}` is saved as `"detect"`, not `["detect"]`. The scorer counts it as one failure, `invalid action list`, and the run ends. It is not an unusable reply or a provider error, so do not put it in `error`. Do the same in both arms.

Do not send or record another round once a run has ended. The scorer enforces this only for endings it can detect from the rounds: a finished route, a refused action name, an invalid action list (which includes a reply of more than 64 actions) or six rounds. It performs no later rounds, scores the run as it stood and counts the extra ones in `rejected_rounds`. That should be 0. If it is not, say so when reporting the row.

An `error` does not stop the replay. Rounds recorded after a provider error, a timeout or an unusable reply are still performed and can make the run score as completed with `rejected_rounds` at 0. Before scoring a record with an `error`, compare its rounds with the conversation. Take out any that came after the error. Keep the raw records separately and report any exclusions with the row.

## Record and report

- `usage`: the token fields exactly as the CLI reports them, summed over every call up to and including the one that ended the run, even if its reply was unusable. Use null when they are missing. Do not estimate. `seconds`: wall time over the same calls, which includes provider delays.
- Leave calls made after the run ended out of `usage` and `seconds`, in both arms. Report those calls and their usage and time separately, and keep their raw records.
- `completed` comes from the real bytes, the current check and the digest, not from what the agent said. `false_success` means the route finished but that check rejected the result.
- `units` counts everything spent, including failed work and detection. A failed `detect` costs its full price. Never report only the last successful part or the predicted cost.
- Say in the report that `trial/paired-brief.txt` does not tell agents about the 64-action or six-round caps, in either arm.
- Report the effort of preparing the action model separately. `python3 trial/paired.py` prints its size in bytes. The time to write it was not measured.
- Show all eight rows, including failures, before any summary. With one run per cell, describe differences and do not claim an average effect, savings or general productivity.

**Recommend Compass** for this kind of job only if the assisted arm avoids a mistake or wasted units that the plain arm makes, and not merely because both arms chose the same route. If the arms match, recommend the simpler method.
