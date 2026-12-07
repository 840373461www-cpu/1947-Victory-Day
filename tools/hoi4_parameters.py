"""Parameter contracts checked against local 1.19.2 documentation.

Source files are documentation/effects_documentation.md and
documentation/triggers_documentation.md, at the heading matching each command.
add_building_construction has a terse description only. Its four keys were
also checked against 4,587 original calls across focuses, on_actions, scripted
effects, events and country histories. Unknown nested math expressions remain
the responsibility of the engine.
"""
from hoi4_parser import BareValueNode, BlockNode

EVENT_KEYS = {"id", "hours", "days", "months", "random_hours", "random_days", "random", "tooltip"}
# allowed keys, required keys, at least one of these keys when non-empty
PARAMETERS = {
    "country_event": (EVENT_KEYS, {"id"}, set()),
    "news_event": (EVENT_KEYS, {"id"}, set()),
    "state_event": (EVENT_KEYS | {"trigger_for"}, {"id"}, set()),
    "add_building_construction": ({"type", "level", "instant_build", "province"}, {"type", "level"}, set()),
    "add_timed_idea": ({"idea", "days", "months", "years"}, {"idea"}, {"days", "months", "years"}),
    "swap_ideas": ({"remove_idea", "add_idea", "add_days", "days"}, {"remove_idea", "add_idea"}, set()),
    "add_dynamic_modifier": ({"modifier", "days", "scope"}, {"modifier"}, set()),
    "has_dynamic_modifier": ({"modifier", "scope"}, {"modifier"}, set()),
    "clamp_variable": ({"var", "min", "max"}, {"var"}, {"min", "max"}),
    "clamp_temp_variable": ({"var", "min", "max"}, {"var"}, {"min", "max"}),
    "add_to_array": ({"array", "value", "index"}, {"array"}, set()),
    "remove_from_array": ({"array", "value", "index"}, {"array"}, set()),
    "is_in_array": ({"array", "value"}, {"array", "value"}, set()),
    "set_variable": ({"var", "value", "tooltip"}, {"var", "value"}, set()),
    "set_temp_variable": ({"var", "value", "tooltip"}, {"var", "value"}, set()),
    "divide_temp_variable": ({"var", "value", "if_zero"}, {"var", "value"}, set()),
    "check_variable": ({"var", "value", "compare", "tooltip"}, {"var", "value"}, set()),
    "set_country_flag": ({"flag", "value", "days"}, {"flag"}, set()),
    "set_global_flag": ({"flag", "value", "days"}, {"flag"}, set()),
}
SHORTHAND_KEYS = {
    "add_to_array": "array", "remove_from_array": "array", "is_in_array": "array",
    "set_variable": "var", "set_temp_variable": "var",
    "divide_temp_variable": "var", "check_variable": "var",
}
COMPARE_VALUES = {"less_than", "less_than_or_equals", "greater_than", "greater_than_or_equals",
                  "equals", "not_equals"}


def parameter_errors(statement, ctx):
    """Yield parameter diagnostics; UNRELIABLE_IF_ZERO is a warning."""
    key = statement.key.lower()
    rule = PARAMETERS.get(key)
    block = statement.value
    if rule is None or not isinstance(block, BlockNode):
        return
    allowed, required, at_least_one = rule
    assignments = list(block.assignments())
    names = {item.key for item in assignments}
    if key == "check_variable":
        compare = block.get("compare")
        if isinstance(compare, BareValueNode) and compare.value not in COMPARE_VALUES and not dynamic_reference(compare.value):
            yield compare, "INVALID_COMPARISON", f"Unknown variable comparator '{compare.value}'"
    if key in {"set_country_flag", "set_global_flag"} and "days" in names and "value" not in names:
        yield statement, "FLAG_TIMER_MISSING_VALUE", f"{key} with 'days' must include 'value = 1' or the flag evaluates false"
    if key == "divide_temp_variable":
        for parameter in assignments:
            if parameter.key == "if_zero":
                yield parameter, "UNRELIABLE_IF_ZERO", "1.19.2 a729 did not honor if_zero=7 in the zero-divisor probe; use an explicit condition for fallback values"
    discriminator = SHORTHAND_KEYS.get(key)
    if discriminator and discriminator not in names:
        # A single arbitrary variable/array key is a documented shorthand.
        operands = [item for item in assignments if item.key not in allowed]
        if len(operands) == 1 and not (names & (required - {discriminator})):
            return
    for parameter in assignments:
        if parameter.key not in allowed:
            yield parameter, "UNKNOWN_PARAMETER", f"Unknown {key} parameter '{parameter.key}'"
    for missing in sorted(required - names):
        yield statement, "MISSING_PARAMETER", f"{key} requires '{missing}'"
    if at_least_one and not (names & at_least_one):
        yield statement, "MISSING_PARAMETER", f"{key} requires at least one of {sorted(at_least_one)}"
    if key == "add_building_construction":
        building = block.get("type")
        if isinstance(building, BareValueNode) and building.value not in ctx.buildings and not dynamic_reference(building.value):
            yield building, "UNKNOWN_BUILDING", f"Unknown building type '{building.value}'"


def dynamic_reference(value):
    return value.startswith(("var:", "event_target:", "global.", "ROOT.", "FROM.", "PREV.", "THIS.")) or "$" in value or "[" in value


def reference_errors(statement, scope, ctx):
    key = statement.key.lower()
    value = statement.value
    idea_nodes = []
    character_nodes = []
    if key in {"add_ideas", "remove_ideas", "has_idea"}:
        if isinstance(value, BareValueNode):
            idea_nodes.append(value)
        elif isinstance(value, BlockNode):
            idea_nodes.extend(value.bare_values())
    if isinstance(value, BlockNode):
        fields = {"add_timed_idea": ("idea",), "swap_ideas": ("add_idea", "remove_idea")}
        idea_nodes.extend(value.get(field) for field in fields.get(key, ()))
    if key in {"recruit_character", "has_character"} and isinstance(value, BareValueNode):
        character_nodes.append(value)
    if key == "promote_character":
        if isinstance(value, BlockNode):
            character_nodes.append(value.get("character"))
        elif isinstance(value, BareValueNode):
            if not (scope in {"ANY", "CHARACTER"} and value.value in (ctx.sub_ideologies | {"yes"})):
                character_nodes.append(value)
    for nodes, valid, code, kind in ((idea_nodes, ctx.ideas, "UNKNOWN_IDEA", "Idea"),
                                     (character_nodes, ctx.characters, "UNKNOWN_CHARACTER", "Character")):
        for node in nodes:
            if isinstance(node, BareValueNode) and node.value not in valid and not dynamic_reference(node.value):
                yield node, code, f"{kind} '{node.value}' not found in effective definitions"
