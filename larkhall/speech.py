import os
from urllib.parse import quote

import requests


BASE_URL = "https://api.elevenlabs.io/v1"
AUDIO_TYPES = {
    "wav": "audio/wav", "mp3": "audio/mpeg", "m4a": "audio/mp4",
    "ogg": "audio/ogg", "webm": "audio/webm",
}
MAX_AUDIO_BYTES = 10 * 1024 * 1024


class SpeechError(RuntimeError):
    pass


class ElevenLabsSpeech:
    def __init__(self, api_key, voice_id):
        self._api_key = api_key
        self._voice_id = voice_id

    def _post(self, path, **kwargs):
        response = requests.post(f"{BASE_URL}/{path}", headers={"xi-api-key": self._api_key},
                                 timeout=(5, 30), allow_redirects=False, **kwargs)
        if not 200 <= response.status_code < 300:
            raise SpeechError("The speech service did not complete the request.")
        return response

    def transcribe(self, audio, kind):
        if kind not in AUDIO_TYPES or not audio or len(audio) > MAX_AUDIO_BYTES:
            raise SpeechError("Use a supported audio file no larger than 10 MB.")
        try:
            response = self._post("speech-to-text", data={"model_id": "scribe_v2"},
                                  files={"file": (f"question.{kind}", audio, AUDIO_TYPES[kind])})
            text = response.json()["text"].strip()
            if not text:
                raise SpeechError("No speech was detected. Try again or type your question.")
            return text
        except (requests.RequestException, KeyError, TypeError, AttributeError, ValueError):
            raise SpeechError("Could not transcribe this recording. Try again or type your question.") from None

    def speak(self, text):
        try:
            response = self._post(f"text-to-speech/{quote(self._voice_id, safe='')}",
                                  params={"output_format": "mp3_44100_128"},
                                  json={"text": text, "model_id": "eleven_multilingual_v2"})
            return response.content
        except requests.RequestException:
            raise SpeechError("Could not speak the answer. You can still read it below.") from None


def configured_speech():
    key, voice = os.getenv("ELEVENLABS_API_KEY"), os.getenv("ELEVENLABS_VOICE_ID")
    return ElevenLabsSpeech(key, voice) if key and voice else None
