import httpx

from evie.core import pending
from evie.src import registry
from evie.core.agent import NOT_YET, Agent, is_yes
from evie.utils import config


def test_text_is_sent_only_after_approval_and_only_to_the_owner(monkeypatch, tmp_path):
    sent = []

    def post(url, json, timeout):
        sent.append(json)
        return httpx.Response(200, request=httpx.Request("POST", url))

    monkeypatch.setattr(config, "TELEGRAM_BOT_TOKEN", "token")
    monkeypatch.setattr(config, "TELEGRAM_CHAT_ID", "42")
    monkeypatch.setattr(pending, "PATH", tmp_path / "pending.json")
    monkeypatch.setattr(httpx, "post", post)

    assert registry.call("send_to_my_phone", {"text": "hi"}) == registry.NEEDS_APPROVAL
    pending.save(*registry.take_blocked())
    assert not sent
    name, args = pending.take()
    assert pending.take() is None  # asked once only
    assert registry.call(name, args, approved=True) == "sent to your phone"
    assert sent == [{"chat_id": "42", "text": "hi"}]


def test_pending_cannot_name_a_tool_that_is_not_a_write(monkeypatch, tmp_path):
    monkeypatch.setattr(pending, "PATH", tmp_path / "pending.json")
    pending.save("open_app", {"name": "x"})
    assert pending.take() is None


def test_spoken_yes_as_it_is_heard():
    for said in ["Yaa, Send It!", "yes", "Yeah send it.", "haan", "Send it now", "Yeah, sure.", "Sure.",
                 "Yeah, Seteh it. Seteh it. Seteh it.", "Seteh, yes.", "Go ahead.", "Yes, do it.", "Send it.",
                 "Set it.", "Hey Evie, yes, send the message.", "Absolutely.", "Go for it.", "Alright, do it.",
                 "Haan bhej do.", "Theek hai.", "Kar do.", "Correct.", "Yes please, set the reminder."]:
        assert is_yes(said), said
    for said in ["You can text me but with the links.", "yes but change day two", "ok, wait", "yesterday",
                 "Yeah, set it to serve Amazon.", "No.", "not now", "seven", "Thank you.", "now",
                 "Hey Evie.", "Yes, but for 7 pm.", "Set it for tomorrow.", "Send it to mom.", "Band karo.",
                 "Dont.", "Don't send.", "Nahi.", "Haan nahi.", "Mat bhejo."]:
        assert not is_yes(said), said


def test_a_claim_of_done_is_corrected_while_the_send_is_waiting(monkeypatch, tmp_path):
    monkeypatch.setattr(pending, "PATH", tmp_path / "pending.json")

    class Boasting:
        def __init__(self, reply):
            self.reply = reply

        def stream(self, text):
            pending.save("send_to_my_phone", {"text": "plan"})
            yield self.reply

    for reply, corrected in [("Done on my end.", True), ("Should I text it now?", False)]:
        agent = Agent.__new__(Agent)  # no real provider or network
        agent.pending, agent.provider, agent.routed = None, Boasting(reply), []
        assert (NOT_YET in agent.respond("text me the plan")) is corrected, reply
        assert agent.pending == ("send_to_my_phone", {"text": "plan"})
