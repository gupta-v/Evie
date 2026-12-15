"""Pause termusic while the user talks and Evie answers, then resume it.

Music in the mic is heard as speech, and the user cannot hear Evie over it.
"""
import re

from evie.services.music.termusic import Termusic, TermusicError

# shortcut: a word check, not the tool calls (Hermes runs those in another process); if the user asked
# for anything music, Evie leaves the player as that command left it
_MUSIC_WORDS = re.compile(r"\b(pause|stop|play|resume|next|skip|previous|song|music|track|volume|shuffle)\b", re.I)


class Duck:
    def __init__(self, player=None):
        # autostart off and no window: checking whether music plays must never start the player
        self.player = player or Termusic(autostart=False)
        self.paused = False

    def hold(self) -> None:
        """The user started talking: pause music if it is playing."""
        if self.paused:
            return
        try:
            self.paused = self.player.status()["state"] == "playing" and self.player.pause() == "paused"
        except TermusicError:  # player not running: nothing to pause
            pass

    def release(self, said: str = "") -> None:
        """The turn is over: resume what `hold` paused, unless the user gave a music command."""
        paused, self.paused = self.paused, False
        if not paused or _MUSIC_WORDS.search(said):
            return
        try:
            if self.player.status()["state"] == "paused":
                self.player.play()
        except TermusicError:
            pass
