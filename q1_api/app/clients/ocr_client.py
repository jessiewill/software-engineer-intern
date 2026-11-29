"""HTTP client for the external OCR service."""

import os
import time

import httpx


class OcrError(Exception):
    def __init__(self, reason: str, attempts: int):
        super().__init__(reason)
        self.reason = reason
        self.attempts = attempts


class OcrClient:
    def __init__(self):
        self.url = os.getenv(
            "OCR_URL",
            "http://localhost:9100/ocr/parse",
        )
        self.max_attempts = 3
        self.http = httpx.Client(
            timeout=httpx.Timeout(3.0, connect=1.0),
            trust_env=False,
        )

    def close(self):
        self.http.close()

    def parse(self, case_id: str, image_ref: str) -> dict:
        last_reason = "OCR request failed"

        for attempt in range(1, self.max_attempts + 1):
            try:
                response = self.http.post(
                    self.url,
                    json={
                        "case_id": case_id,
                        "image_ref": image_ref,
                    },
                )
            except httpx.TimeoutException:
                last_reason = "OCR request timed out"
            except httpx.RequestError:
                last_reason = "Could not connect to OCR service"
            else:
                if response.status_code == 200:
                    return {
                        "fields": response.json(),
                        "attempts": attempt,
                    }

                if response.status_code == 422:
                    reason = response.json().get(
                        "error",
                        "Unreadable identity-card image",
                    )
                    raise OcrError(reason, attempt)

                if response.status_code != 500:
                    raise OcrError(
                        f"OCR returned HTTP {response.status_code}",
                        attempt,
                    )

                last_reason = "OCR returned HTTP 500"

            if attempt < self.max_attempts:
                time.sleep(0.5 * (2 ** (attempt - 1)))

        raise OcrError(
            f"{last_reason}; exhausted {self.max_attempts} attempts",
            self.max_attempts,
        )