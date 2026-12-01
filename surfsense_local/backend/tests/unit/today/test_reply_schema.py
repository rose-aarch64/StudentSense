import json

from modules.today.reply_schema import ModelAction, parse_reply


def test_a_well_formed_reply_parses() -> None:
    """The text and an action naming a workspace and a source by its words."""
    raw = json.dumps(
        {
            "text": "Opening it.",
            "actions": [
                {"action": "open_document", "workspace": "Bio", "title": "Lab notes"}
            ],
        }
    )

    reply = parse_reply(raw)

    assert reply is not None
    assert reply.text == "Opening it."
    assert reply.actions == (
        ModelAction("open_document", "Bio", "Lab notes", (), False),
    )


def test_text_that_is_not_json_is_not_a_reply() -> None:
    """A model answering unconstrained shows its words as they came."""
    assert parse_reply("Two things today.") is None


def test_json_without_text_is_not_a_reply() -> None:
    """Without the words to show there is nothing to show."""
    assert parse_reply('{"actions": []}') is None


def test_an_unknown_action_is_dropped_and_the_rest_kept() -> None:
    """A made-up action name is ignored, not an error that loses the reply."""
    raw = json.dumps(
        {
            "text": "Done.",
            "actions": [
                {"action": "delete_everything"},
                "not an object",
                {"action": "switch_workspace", "workspace": "Bio"},
            ],
        }
    )

    reply = parse_reply(raw)

    assert reply is not None
    assert reply.actions == (ModelAction("switch_workspace", "Bio", None, (), False),)


def test_missing_actions_means_none() -> None:
    """A reply with only words is a reply."""
    reply = parse_reply('{"text": "Hi"}')

    assert reply is not None
    assert reply.actions == ()
