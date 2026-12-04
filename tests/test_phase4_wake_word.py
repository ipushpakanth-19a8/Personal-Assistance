"""Phase 4 tests: Wake word matching and Push-to-Talk interruption."""

from __future__ import annotations

from edward.voice.wake_word import WakeWordDetector


def test_wake_word_transcript_and_ptt():
    detector = WakeWordDetector(wake_phrase="hey edward")
    assert detector.match_transcript("Hey Edward, open Chrome") is True
    assert detector.match_transcript("Edward check my CPU") is True
    assert detector.match_transcript("Random unrelated sentence") is False

    assert detector.consume_ptt() is False
    detector.trigger_ptt()
    assert detector.consume_ptt() is True
    assert detector.consume_ptt() is False
