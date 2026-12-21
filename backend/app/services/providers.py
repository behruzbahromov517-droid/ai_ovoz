import httpx
from fastapi import HTTPException
from ..config import settings

class AIProviderError(HTTPException):
    pass

class ImageToVideoProvider:
    async def create(self, image_bytes: bytes, prompt: str, motion: str):
        if not settings.runway_api_key:
            raise HTTPException(status_code=503, detail="Image-to-video API is not configured. Set RUNWAY_API_KEY in backend/.env.")
        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.post(settings.runway_api_url, headers={"Authorization": f"Bearer {settings.runway_api_key}"}, json={"prompt": prompt or motion, "model": "gen4_turbo"})
            if r.status_code >= 400:
                raise HTTPException(status_code=502, detail=f"Image-to-video provider error: {r.text}")
            return r.json()

class TextToSpeechProvider:
    async def create(self, text: str, voice: str = "natural"):
        if not settings.elevenlabs_api_key:
            raise HTTPException(status_code=503, detail="Text-to-speech API is not configured. Set ELEVENLABS_API_KEY in backend/.env.")
        url = f"https://api.elevenlabs.io/v1/text-to-speech/{settings.elevenlabs_voice_id}"
        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.post(url, headers={"xi-api-key": settings.elevenlabs_api_key, "Content-Type": "application/json"}, json={"text": text, "model_id": "eleven_multilingual_v2"})
            if r.status_code >= 400:
                raise HTTPException(status_code=502, detail=f"Text-to-speech provider error: {r.text}")
            return r.content

class TalkingPhotoProvider:
    async def create(self, image_bytes: bytes, text: str = "", audio_bytes: bytes | None = None):
        if not settings.replicate_api_token:
            raise HTTPException(status_code=503, detail="Talking-photo API is not configured. Set REPLICATE_API_TOKEN in backend/.env.")
        if not settings.replicate_talking_model:
            raise HTTPException(status_code=503, detail="Talking-photo model is not configured. Set REPLICATE_TALKING_MODEL to a compatible Replicate model version.")
        import base64
        source_image = "data:image/png;base64," + base64.b64encode(image_bytes).decode()
        model_input = {"source_image": source_image, "text": text}
        if audio_bytes:
            model_input["driving_audio"] = "data:audio/mpeg;base64," + base64.b64encode(audio_bytes).decode()
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                "https://api.replicate.com/v1/predictions",
                headers={"Authorization": f"Bearer {settings.replicate_api_token}", "Content-Type": "application/json"},
                json={"version": settings.replicate_talking_model, "input": model_input},
            )
            if response.status_code >= 400:
                raise HTTPException(status_code=502, detail=f"Talking-photo provider error: {response.text}")
            return response.json()
