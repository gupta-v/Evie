from evie.utils.history import trim


def test_trim_whole_turns():
    """Old turns are dropped whole, so a tool result never loses its call."""
    h = [{"role": "user", "content": "one"}, {"role": "assistant", "content": [1]},
         {"role": "user", "content": [{"type": "tool_result"}]}, {"role": "assistant", "content": [2]},
         {"role": "user", "content": "two"}, {"role": "assistant", "content": [3]},
         {"role": "user", "content": "three"}]
    trim(h, lambda m: m["role"] == "user" and isinstance(m["content"], str), 2)
    assert [m["content"] for m in h] == ["two", [3], "three"]  # the tool result went with its turn
    trim(h, lambda m: m["role"] == "user" and isinstance(m["content"], str), 5)
    assert len(h) == 3                                       # under the cap: untouched
