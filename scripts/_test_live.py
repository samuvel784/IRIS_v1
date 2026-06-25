import sys, os, json, asyncio, traceback
os.environ["QT_QPA_PLATFORM"] = "offscreen"
from main import TOOL_DECLARATIONS, LIVE_MODEL, _get_api_key
print(f"Tools: {len(TOOL_DECLARATIONS)}")
from google.genai import types
import google.genai as genai
key = _get_api_key()
client = genai.Client(api_key=key, http_options={"api_version": "v1beta"})
async def test_live():
    print("Connecting...", flush=True)
    try:
        async with client.aio.live.connect(
            model=LIVE_MODEL,
            config=types.LiveConnectConfig(
                response_modalities=["AUDIO"],
                output_audio_transcription={},
                input_audio_transcription={},
                system_instruction="Say hello briefly.",
                tools=[{"function_declarations": TOOL_DECLARATIONS}],
                speech_config=types.SpeechConfig(
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Despina")
                    )
                ),
            )
        ) as session:
            print("Connected! Waiting...", flush=True)
            async for response in session.receive():
                if response.data:
                    print(f"AUDIO: {len(response.data)} bytes", flush=True)
                if response.server_content:
                    sc = response.server_content
                    if sc.output_transcription and sc.output_transcription.text:
                        print(f"TEXT: {sc.output_transcription.text[:200]}", flush=True)
                    if sc.turn_complete:
                        print("Turn complete", flush=True)
                        break
    except Exception as e:
        print(f"ERROR: {type(e).__name__}: {e}", flush=True)
        traceback.print_exc()
asyncio.run(test_live())
