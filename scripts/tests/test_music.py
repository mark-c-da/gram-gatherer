"""Album lists, cue-timed frames, and the song (tabs/chords) type."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

from lib.classify import (  # noqa: E402
    caption_sufficient,
    classify,
    extract_album_mentions,
    extract_chords,
    extract_key_capo,
    extract_progressions,
    structure_item,
)
from lib.extract import (  # noqa: E402
    ExtractResult,
    _frame_refs,
    album_cue_plan,
    extract_text,
    song_frame_plan,
)
from lib.fetch import FetchResult  # noqa: E402
from lib.parse import InstagramRef  # noqa: E402
from lib.write import render_markdown  # noqa: E402

TRANSCRIPT = (
    "Here's six albums that drop this week that are too good for you to be sleeping on, "
    "starting with The Sword and The Soaring by Navy Blue. Navy Blue continues to grow. "
    "My favorite songs are Sunlight of the Spira and 24 Gospel. "
    "Inside out by Flower Child, the Atlanta-based artist and producer crafted a lush soundscape. "
    "Mood Control by Black Odyssey. Black Odyssey is truly in a lane of his own. "
    "Mouladek, Hotep Luxury by Maroof. The New Jersey-based artist blends Neo Soul. "
    "Scram by Domo Genesis and Grey Matter. Domo Genesis has evolved. "
    "Finally, 2002 by Shy Guy and Jay Boogs. This project has that golden era soul."
)

CHORD_CAPTION = "Easy Wonderwall chords\nVerse: Em G D A7sus4\nChorus: C D Em\nCapo 2"


def _ref() -> InstagramRef:
    return InstagramRef(url="https://www.instagram.com/reel/AbC/", shortcode="AbC")


class AlbumMentionTests(unittest.TestCase):
    def test_spoken_list(self) -> None:
        mentions = extract_album_mentions(TRANSCRIPT)
        self.assertEqual(
            mentions,
            [
                ("The Sword and The Soaring", "Navy Blue"),
                ("Inside out", "Flower Child"),
                ("Mood Control", "Black Odyssey"),
                ("Hotep Luxury", "Maroof"),
                ("Scram", "Domo Genesis and Grey Matter"),
                ("2002", "Shy Guy and Jay Boogs"),
            ],
        )

    def test_dash_bullets(self) -> None:
        text = "- *Blonde* — Frank Ocean\n- Mood Swings - Lauryn Hill\nplain line - not a bullet"
        self.assertEqual(
            extract_album_mentions(text),
            [("Blonde", "Frank Ocean"), ("Mood Swings", "Lauryn Hill")],
        )

    def test_credit_lines_are_not_albums(self) -> None:
        self.assertEqual(extract_album_mentions("Photo by John Smith"), [])
        self.assertEqual(extract_album_mentions("the best album by Kendrick Lamar"), [])

    def test_album_beats_book_for_title_by_artist(self) -> None:
        self.assertEqual(classify(TRANSCRIPT), "album")

    def test_book_lists_stay_books(self) -> None:
        text = "Books mentioned\nAtomic Habits by James Clear\nQuiet by Susan Cain"
        self.assertEqual(classify(text), "book")

    def test_structure_writes_albums_and_curator(self) -> None:
        item = structure_item(TRANSCRIPT, fallback_author="Don Chenz")
        self.assertEqual(item.item_type, "album")
        self.assertEqual(item.fields["curator"], "Don Chenz")
        self.assertEqual(len(item.albums), 6)
        self.assertEqual(item.albums[0], "*The Sword and The Soaring* — Navy Blue")

    def test_hook_caption_is_not_sufficient(self) -> None:
        self.assertFalse(caption_sufficient("These 6 new albums are INCREDIBLE #hiphop"))
        self.assertTrue(caption_sufficient(TRANSCRIPT))


class SongTests(unittest.TestCase):
    def test_chords_and_progressions(self) -> None:
        self.assertEqual(extract_chords(CHORD_CAPTION), ["Em", "G", "D", "A7sus4", "C"])
        self.assertEqual(
            extract_progressions(CHORD_CAPTION),
            ["Verse: Em G D A7sus4", "Chorus: C D Em"],
        )
        self.assertEqual(extract_key_capo(CHORD_CAPTION), "Capo 2")

    def test_prose_is_not_chords(self) -> None:
        self.assertEqual(extract_chords("A G is a letter, and so is D"), [])

    def test_classify_and_sufficiency(self) -> None:
        self.assertEqual(classify(CHORD_CAPTION), "song")
        self.assertTrue(caption_sufficient(CHORD_CAPTION))
        vague = (
            "How to play this song, chords are in the video. Guitar tutorial for "
            "beginners, learn it in five minutes with me today"
        )
        self.assertEqual(classify(vague), "song")
        self.assertFalse(caption_sufficient(vague))

    def test_structure_song(self) -> None:
        item = structure_item(CHORD_CAPTION, fallback_author="guitarteacher")
        self.assertEqual(item.item_type, "song")
        self.assertEqual(item.folder, "songs")
        self.assertEqual(item.chords, ["Em", "G", "D", "A7sus4", "C"])
        self.assertEqual(item.fields["key_capo"], "Capo 2")

    def test_hashtag_only_tab_reel_is_a_song(self) -> None:
        caption = "Jingle belll rock #christmastime #guitartabs #tabs #foryou\n\n11—11-11—"
        item = structure_item(caption, fallback_author="poster")
        self.assertEqual(item.item_type, "song")
        self.assertEqual(item.title, "Jingle belll rock")
        self.assertFalse(caption_sufficient(caption))

    def test_learn_x_on_guitar_title(self) -> None:
        item = structure_item(
            "Learn Carol of the Bells on fingerstyle guitar.\n\n#guitartab #fingerstyle", "Rob"
        )
        self.assertEqual(item.item_type, "song")
        self.assertEqual(item.title, "Carol of the Bells")

    def test_ocr_noise_filter_keeps_titles_chords_and_tab_lines(self) -> None:
        from lib.extract import _drop_ocr_noise

        raw = "NTT EE ;\nCarol of the Bells\nALT\n0 0 0\nAm F C G\ne|--3--0--|\nFingereyle 4\n\\ Hy),"
        kept = _drop_ocr_noise(raw).splitlines()
        self.assertIn("Carol of the Bells", kept)
        self.assertIn("Am F C G", kept)
        self.assertIn("e|--3--0--|", kept)
        self.assertNotIn("NTT EE ;", kept)
        self.assertNotIn("\\ Hy),", kept)

    def test_dense_plan(self) -> None:
        plan = song_frame_plan(20.0)
        self.assertEqual(plan.mode, "dense")
        self.assertEqual(plan.count, 20)
        self.assertEqual(song_frame_plan(2.0).count, 6)
        self.assertEqual(song_frame_plan(300.0).count, 30)


class AlbumCuePlanTests(unittest.TestCase):
    SEGMENTS = [
        (0.0, 4.0, "Here are six albums this week."),
        (4.0, 8.0, "Starting with Mood Control by Black Odyssey."),
        (9.0, 10.0, "Next up, Scram by Domo Genesis."),
        (10.5, 12.0, "Finally 2002 by Shy Guy."),
        (20.0, 24.0, "Thanks for watching."),
    ]

    def test_frames_follow_cues(self) -> None:
        plan = album_cue_plan(self.SEGMENTS, duration=30.0)
        self.assertEqual(plan.mode, "cue")
        self.assertAlmostEqual(plan.timestamps[0], 4.8, places=2)
        self.assertIn(9.8, plan.timestamps)
        self.assertTrue(all(0 < t < 30.0 for t in plan.timestamps))
        # 10.5s cue is within 3s of the previous cue and collapses into it.
        self.assertFalse(any(abs(t - 11.3) < 0.01 for t in plan.timestamps))

    def test_no_cues_gives_empty_plan(self) -> None:
        plan = album_cue_plan([(0.0, 3.0, "Just vibes.")], duration=10.0)
        self.assertEqual(plan.count, 0)


class MusicGateTests(unittest.TestCase):
    def _run(self, caption: str, transcript: str, segments=()):
        fetched = FetchResult(ref=_ref(), caption=caption)
        fetched.videos = [Path("reel.mp4")]
        with mock.patch("lib.extract._whisper_videos") as whisper:
            whisper.return_value = type(
                "P", (), {"text": transcript, "skipped": [], "segments": list(segments)}
            )()
            with mock.patch("lib.extract._frame_ocr_video") as frames:
                frames.return_value = type(
                    "P", (), {"text": "Mood Control", "skipped": [], "frames": [(4.8, "archive/frames/AbC/frame-01.jpg")]}
                )()
                result = extract_text(fetched, skip_media=False, repo_root=Path("."))
        return result, frames

    def test_album_reel_runs_frames_even_when_whisper_rich(self) -> None:
        result, frames = self._run("6 new albums", TRANSCRIPT, AlbumCuePlanTests.SEGMENTS)
        frames.assert_called_once()
        self.assertEqual(frames.call_args.kwargs["music_mode"], "album")
        self.assertEqual(frames.call_args.kwargs["segments"], AlbumCuePlanTests.SEGMENTS)
        self.assertIn("ocr-frames", result.sources_used)
        self.assertEqual(result.frames, [(4.8, "archive/frames/AbC/frame-01.jpg")])

    def test_song_reel_runs_frames_even_when_caption_sufficient(self) -> None:
        result, frames = self._run(CHORD_CAPTION, "")
        self.assertEqual(frames.call_args.kwargs["music_mode"], "song")

    def test_book_reel_still_skips(self) -> None:
        result, frames = self._run(
            "",
            "Here are five psychology books: Thinking Fast and Slow by Kahneman, "
            "Influence by Cialdini, Man's Search for Meaning by Frankl, "
            "Atomic Habits by Clear, and Quiet by Cain.",
        )
        frames.assert_not_called()


class WriteTests(unittest.TestCase):
    def test_album_markdown(self) -> None:
        item = structure_item(TRANSCRIPT, fallback_author="Don Chenz")
        extracted = ExtractResult(
            transcript=TRANSCRIPT,
            sources_used=["whisper", "ocr-frames"],
            frames=[(4.8, "archive/frames/AbC/frame-01.jpg")],
        )
        md = render_markdown(_ref(), item, extracted)
        self.assertIn("**Curator:** Don Chenz", md)
        self.assertIn("## Albums\n- *The Sword and The Soaring* — Navy Blue", md)
        self.assertIn("## Frames\n- t=4.8s — archive/frames/AbC/frame-01.jpg", md)
        self.assertLess(md.index("## Frames"), md.index("## Raw"))

    def test_song_markdown(self) -> None:
        item = structure_item(CHORD_CAPTION, fallback_author="guitarteacher")
        md = render_markdown(_ref(), item, ExtractResult(caption=CHORD_CAPTION, sources_used=["caption"]))
        self.assertIn("type: song", md)
        self.assertIn("**Chords:** Em, G, D, A7sus4, C", md)
        self.assertIn("**Key / capo:** Capo 2", md)
        self.assertIn("## Progression\n- Verse: Em G D A7sus4", md)
        self.assertNotIn("## Frames", md)

    def test_frame_refs_map_filenames_to_timestamps(self) -> None:
        paths = [Path("frames/frame-01.jpg"), Path("frames/frame-02.jpg")]
        refs = _frame_refs(paths, (1.5, 3.0), "AbC", Path("."))
        self.assertEqual(
            refs,
            [(1.5, "archive/frames/AbC/frame-01.jpg"), (3.0, "archive/frames/AbC/frame-02.jpg")],
        )
        self.assertEqual(_frame_refs(paths, (1.5, 3.0), "AbC", None), [])


if __name__ == "__main__":
    unittest.main()
