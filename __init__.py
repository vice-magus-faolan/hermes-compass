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
                             "probe": {"type": "string", "description": "Observe this fact instead of predicting effects"}}}
    schema = {"name": "compass_plan",
              "description": "Advisory least-cost route or validate a named route. Pass observed facts; null/missing means unknown. Each action needs effects OR probe. Grants are external assumptions, not permissions. Never executes; re-call after observations.",
              "parameters": {"type": "object", "additionalProperties": False,
                             "required": ["goal", "actions"],
                             "properties": {"state": facts, "goal": facts, "grants": names,
                                            "revision": {"type": "string"},
                                            "evidence": {"type": "object", "description": "By fact: {source, revision}; old entries go unknown"},
                                            "actions": {"type": "array", "items": action, "maxItems": 64},
                                            "limit": {"type": "integer", "minimum": 0, "maximum": 4096},
                                            "validate": names}}}
    ctx.register_tool(name="compass_plan", toolset="compass", schema=schema, handler=handle)
