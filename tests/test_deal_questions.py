from io import BytesIO
from pathlib import Path
from re import findall
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from larkhall.deal_questions import transcribe_audio


PAGE = Path(__file__).resolve().parents[1] / "pages" / "5_Decision.py"


class FakeSpeech:
    def __init__(self):
        self.spoken = []

    def transcribe(self, audio, kind):
        if kind != "wav":
            raise ValueError(kind)
        return audio.decode()

    def speak(self, text):
        self.spoken.append(text)
        return b"ID3"


def fake_upload(transcript):
    audio = BytesIO(transcript.encode())
    audio.name = "question.wav"
    return audio


def chart_spend(app):
    bars = next(item.proto.body for item in app.get("html") if "data-spend=" in item.proto.body)
    return sum(float(value) for value in findall(r'data-spend="([^"]+)"', bars))


class DealVoiceTest(TestCase):
    def test_speech_explanation_retry_and_confirmed_trial(self):
        speech = FakeSpeech()
        with TemporaryDirectory() as reviews, patch.dict("os.environ", LARKHALL_REVIEW_DIR=reviews), patch(
            "larkhall.deal_questions.configured_speech", return_value=speech,
        ):
            app = AppTest.from_file(str(PAGE)).run()
            app.radio(key="decision_input_mode").set_value("Illustrative £12,000 repeat-delivery example").run()
            self.assertFalse(app.exception)
            self.assertEqual(app.metric[0].value, "£8,000.00")
            review_ref = app.query_params["decision_review"]

            def submit_recorded(transcript):
                captured = transcribe_audio(speech, fake_upload(transcript))
                app.text_input[0].set_value(captured).run()
                next(button for button in app.button if button.label == "Ask").click().run()

            submit_recorded("Why is my upfront spend higher than the cost of the first delivery?")
            self.assertIn("Upfront spend is £8,000", speech.spoken[-1])
            self.assertEqual(chart_spend(app), 8000)
            self.assertIn("Delivery 2 adds £4,000 on 5 February 2027", speech.spoken[-1])
            self.assertIn("Illustrative test case", speech.spoken[-1])
            self.assertTrue(any("](#what-you-pay-upfront)" in line.value for line in app.markdown))

            submit_recorded("Make it one trial delivery.")
            self.assertTrue(any("Current number of deliveries: **2**" in line.value for line in app.markdown))
            self.assertEqual(app.metric[0].value, "£8,000.00")
            next(button for button in app.button if button.label == "Try again").click().run()
            self.assertEqual(app.metric[0].value, "£8,000.00")
            self.assertEqual(app.query_params["decision_review"], review_ref)
            self.assertFalse(any(button.label == "Apply change" for button in app.button))
            self.assertEqual(len(speech.spoken), 1)

            submit_recorded("Make it one trial delivery.")
            next(button for button in app.button if button.label == "Edit").click().run()
            app.text_input[1].set_value("Make it 1 trial delivery.")
            next(button for button in app.button if button.label == "Use edited transcript").click().run()
            next(button for button in app.button if button.label == "Apply change").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.radio(key="decision_frequency").value, "Single trial delivery")
            self.assertEqual(app.metric[0].value, "£4,000.00")
            self.assertEqual(app.metric[2].value, "£5,000.00")
            self.assertFalse(app.dataframe[0].value["Cash movement"].str.startswith("Delivery 2:").any())
            self.assertIn("£4,000, £4,000 less than before", speech.spoken[-1])
            self.assertEqual(chart_spend(app), 4000)
            self.assertTrue(any("original Steamline enquiry is unchanged" in line.value for line in app.markdown))
            self.assertNotIn("decision_review", app.query_params)

    def test_no_voice_keys_leave_typed_evidence_available(self):
        with TemporaryDirectory() as reviews, patch.dict(
            "os.environ", LARKHALL_REVIEW_DIR=reviews, ELEVENLABS_API_KEY="", ELEVENLABS_VOICE_ID="",
        ):
            app = AppTest.from_file(str(PAGE)).run()
            self.assertTrue(any("Voice is unavailable" in item.value for item in app.info))
            app.text_input[0].set_value("Why is my upfront spend higher than the cost of the first delivery?").run()
            next(button for button in app.button if button.label == "Ask").click().run()
            self.assertTrue(any("The records cannot establish the full difference. Check Courier" in line.value
                                for line in app.markdown))
