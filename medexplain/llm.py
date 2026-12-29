"""Model katmanı: sistem promptu + içerik + şema -> doğrulanmış Pydantic nesnesi.

Uygulamanın geri kalanı yalnızca generate() fonksiyonunu bilir. Sağlayıcı .env ile seçilir:
  LLM_PROVIDER=gemini  (bulut, GEMINI_API_KEY gerekir)
  LLM_PROVIDER=ollama  (bilgisayarda çalışır, veri dışarı çıkmaz)
"""

import os
import re
import time

import httpx
from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()
MAX_ATTEMPTS = 3
GEMINI_TIMEOUT_S = 60


class LLMError(RuntimeError):
    """Kullanıcıya gösterilebilecek model hatası."""


class InvalidOutputError(LLMError):
    """Model, denemelerin hiçbirinde şemaya uyan çıktı üretemedi."""


class RateLimitError(LLMError):
    """Sağlayıcının istek sınırına ulaşıldı."""

    def __init__(self, retry_after: float | None, daily: bool):
        super().__init__(
            "Gemini'nin günlük ücretsiz istek sınırı doldu. Yarın yeniden deneyin."
            if daily
            else "Gemini istek sınırına ulaşıldı. Bir dakika sonra yeniden deneyin."
        )
        self.retry_after, self.daily = retry_after, daily


class _TransientError(RuntimeError):
    """Yeniden denenebilecek hata."""


def provider() -> str:
    return (os.getenv("LLM_PROVIDER") or "gemini").lower()


def model_name() -> str:
    if provider() == "ollama":
        return os.getenv("OLLAMA_MODEL") or ""
    return os.getenv("GEMINI_MODEL") or "gemini-3.1-flash-lite"


def is_ready() -> bool:
    return bool(model_name() if provider() == "ollama" else os.getenv("GEMINI_API_KEY"))


def is_local() -> bool:
    return provider() == "ollama"


def _rate_limit_error(details: object) -> RateLimitError:
    """429 ayrıntısından bekleme süresini ve sınırın günlük olup olmadığını okur; ikisi de her zaman gelmez."""
    text = str(details)
    delay = re.search(r"retryDelay\W+(\d+(?:\.\d+)?)s", text)
    return RateLimitError(float(delay[1]) if delay else None, "PerDay" in text)


def _gemini(system_prompt: str, content: str, schema: dict) -> str:
    import httpx2  # google-genai bağlantı hatalarını bu kütüphaneyle bildirir
    from google import genai
    from google.genai import errors, types

    client = genai.Client(
        api_key=os.environ["GEMINI_API_KEY"], http_options=types.HttpOptions(timeout=int(GEMINI_TIMEOUT_S * 1000))
    )
    try:
        response = client.models.generate_content(
            model=model_name(),
            contents=content,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt, response_mime_type="application/json", response_json_schema=schema
            ),
        )
    except errors.APIError as e:
        if e.code == 429:
            raise _rate_limit_error(e.details) from e
        if e.code in (500, 503):
            raise _TransientError("Gemini şu anda yanıt vermiyor.") from e
        if e.code == 504:
            raise _TransientError("Gemini zamanında cevap vermedi.") from e
        raise LLMError(f"Gemini hatası ({e.code}): {e.message}") from e
    except httpx2.TimeoutException as e:
        raise _TransientError(f"Gemini {GEMINI_TIMEOUT_S} saniye içinde cevap vermedi.") from e
    except httpx2.TransportError as e:
        raise _TransientError("Gemini bağlantısı kurulamadı veya koptu. İnternet bağlantınızı kontrol edin.") from e
    return response.text or ""


def _ollama(system_prompt: str, content: str, schema: dict) -> str:
    base_url = os.getenv("OLLAMA_BASE_URL") or "http://localhost:11434"
    try:
        r = httpx.post(
            f"{base_url}/api/chat",
            timeout=300,
            json={
                "model": model_name(),
                "stream": False,
                "think": False,
                "format": schema,
                "options": {"temperature": 0, "num_ctx": 8192},
                "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": content}],
            },
        )
    except httpx.ConnectError as e:
        raise LLMError("Ollama'ya bağlanılamadı. Ollama'nın açık olduğundan emin olun.") from e
    except httpx.TimeoutException as e:
        raise LLMError("Yerel model zamanında cevap vermedi. Daha küçük bir model deneyin.") from e
    if r.status_code != 200:
        raise LLMError(f"Ollama hatası ({r.status_code}): {r.text[:200]}")
    return r.json()["message"]["content"]


def generate(system_prompt: str, content: str, schema: type[BaseModel]) -> BaseModel:
    if not is_ready():
        raise LLMError("Model ayarlanmamış. .env dosyasını kontrol edin.")
    call = {"gemini": _gemini, "ollama": _ollama}.get(provider())
    if call is None:
        raise LLMError(f"Bilinmeyen sağlayıcı: {provider()}")
    error: LLMError = LLMError("Model cevap vermedi.")
    for n in range(MAX_ATTEMPTS):
        try:
            return schema.model_validate_json(call(system_prompt, content, schema.model_json_schema()))
        except _TransientError as e:
            error = LLMError(str(e))
            if n < MAX_ATTEMPTS - 1:
                wait = 5 * 3**n
                print(f"{e} {wait} saniye sonra yeniden denenecek ({n + 2}/{MAX_ATTEMPTS}).", flush=True)
                time.sleep(wait)
        except ValueError:  # boş ya da şemaya uymayan çıktı
            error = InvalidOutputError("Model geçerli bir cevap üretemedi.")
    raise error
