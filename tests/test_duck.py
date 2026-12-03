from evie.services.music.duck import Duck


class Player:
    def __init__(self, state):
        self.state, self.calls = state, []

    def status(self):
        return {"state": self.state}

    def pause(self):
        self.calls.append("pause")
        self.state = "paused"
        return "paused"

    def play(self):
        self.calls.append("play")
        self.state = "playing"
        return "resumed"


def test_music_pauses_while_talking_and_resumes_after():
    p = Player("playing")
    duck = Duck(p)
    duck.hold()
    duck.hold()  # a second start in the same turn does nothing
    assert p.state == "paused"
    duck.release("what's the weather in Goa")
    assert p.calls == ["pause", "play"]


def test_music_the_user_did_not_pause_or_asked_to_stop_is_left_alone():
    stopped = Player("stopped")
    Duck(stopped).hold()
    assert stopped.calls == []

    p = Player("playing")
    duck = Duck(p)
    duck.hold()
    duck.release("pause the music")
    assert p.calls == ["pause"]  # the user wanted it paused: no resume
