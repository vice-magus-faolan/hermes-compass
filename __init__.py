"""Stateless Hermes adapter. The same request works on standard input."""
import json

from .compass import answer


def handle(args, **kwargs):
    return json.dumps(answer(args), sort_keys=True)


def register(ctx):
    facts = {"type": "object", "additionalProperties": {"type": ["boolean", "null"]}}
    names = {"type": "array", "items": {"type": "string"}, "maxItems": 64}
    action = {"type": "object", "required": ["name"], "additionalProperties": False,
              "properties": {"name": {"type": "string"}, "pre": facts, "effects": facts,
                             "cost": {"type": "integer", "minimum": 0}, "requires": names,
                             "probe": {"type": "string", "description": "Observe this fact instead of predicting effects"},
                             "changes": names | {"description": "Facts whose content this action replaces even if they stay true"}}}
    actions = {"type": "array", "items": action, "maxItems": 64}
    depends = {"type": "object", "additionalProperties": names,
               "description": "By derived fact: the facts it was established from. A changed input makes it unknown."}
    pack = {"type": "object", "required": ["actions"], "additionalProperties": False,
            "properties": {"actions": actions, "depends": depends}}
    schema = {"name": "compass_plan",
              "description": "Advisory least-cost route or validate a named route. Pass observed facts; null/missing means unknown. Each action needs effects OR probe. Grants are external assumptions, not permissions. Never executes; re-call after observations.",
              "parameters": {"type": "object", "additionalProperties": False,
                             "required": ["goal", "actions"],
                             "properties": {"state": facts, "goal": facts, "grants": names,
                                            "revision": {"type": "string"},
                                            "evidence": {"type": "object", "description": "By fact: {source, revision}; old entries go unknown"},
                                            "actions": actions,
                                            "packs": {"type": "array", "items": pack, "maxItems": 16,
                                                      "description": "Reusable actions and depends, joined with this request's own"},
                                            "depends": depends,
                                            "changed": names | {"description": "Inputs in depends that changed since the state was established, even if still true"},
                                            "limit": {"type": "integer", "minimum": 0, "maximum": 4096},
                                            "compare_probes": {"type": "boolean", "description": "Also weigh each available probe plus the dearer of its true/false continuations against the direct route"},
                                            "validate": names}}}
    ctx.register_tool(name="compass_plan", toolset="compass", schema=schema, handler=handle)
