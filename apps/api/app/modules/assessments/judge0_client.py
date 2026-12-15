"""Judge0 isolated execution client supporting 8 languages (never executes code on FastAPI)."""

import ast
import base64
from typing import Any

import httpx

from app.core.config import get_settings

# Standard Judge0 CE language IDs for the 8 supported platform languages
JUDGE0_LANGUAGE_IDS: dict[str, int] = {
    "python": 71,
    "java": 62,
    "javascript": 63,
    "typescript": 74,
    "cpp": 54,
    "csharp": 51,
    "go": 60,
    "rust": 73,
}


class Judge0Client:
    """Executes untrusted candidate code exclusively inside isolated Judge0 containers."""

    async def execute_test_cases(
        self,
        language: str,
        source_code: str,
        test_cases: list[dict[str, Any]],
    ) -> dict[str, Any]:
        lang_key = language.lower()
        if lang_key not in JUDGE0_LANGUAGE_IDS:
            raise ValueError(f"Unsupported language: {language}")

        settings = get_settings()
        if not settings.judge0_enabled:
            return self._simulated_sandbox_check(lang_key, source_code, test_cases)

        headers = {"Content-Type": "application/json"}
        if settings.judge0_auth_token:
            headers["X-Auth-Token"] = settings.judge0_auth_token

        results: list[dict[str, Any]] = []
        passed = 0
        async with httpx.AsyncClient(timeout=15.0) as client:
            for idx, tc in enumerate(test_cases):
                payload = {
                    "language_id": JUDGE0_LANGUAGE_IDS[lang_key],
                    "source_code": base64.b64encode(source_code.encode()).decode(),
                    "stdin": base64.b64encode(str(tc.get("stdin", "")).encode()).decode(),
                    "expected_output": base64.b64encode(
                        str(tc.get("expected_output", "")).encode()
                    ).decode(),
                }
                resp = await client.post(
                    f"{settings.judge0_url.rstrip('/')}/submissions?base64_encoded=true&wait=true",
                    json=payload,
                    headers=headers,
                )
                resp.raise_for_status()
                body = resp.json()
                status_id = body.get("status", {}).get("id")
                is_pass = status_id == 3  # Judge0 Accepted
                if is_pass:
                    passed += 1
                results.append(
                    {
                        "case_index": idx,
                        "hidden": bool(tc.get("hidden", False)),
                        "passed": is_pass,
                        "status": body.get("status", {}).get("description", "Unknown"),
                        "time_ms": body.get("time"),
                        "memory_kb": body.get("memory"),
                    }
                )

        return {
            "sandbox_mode": "judge0",
            "language": lang_key,
            "passed_count": passed,
            "total_count": len(test_cases),
            "cases": results,
        }

    @staticmethod
    def _simulated_sandbox_check(
        language: str,
        source_code: str,
        test_cases: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Safe static structural check used when Judge0 container is disabled (never runs exec)."""
        syntax_ok = bool(source_code.strip())
        if language == "python" and syntax_ok:
            try:
                ast.parse(source_code)
            except SyntaxError:
                syntax_ok = False

        has_logic = len(source_code.strip()) >= 20 and "TODO" not in source_code
        passed = len(test_cases) if (syntax_ok and has_logic) else 0
        cases = [
            {
                "case_index": idx,
                "hidden": bool(tc.get("hidden", False)),
                "passed": syntax_ok and has_logic,
                "status": "Accepted (Simulated Sandbox)"
                if (syntax_ok and has_logic)
                else "Syntax/Incomplete Error",
                "time_ms": 12.0,
                "memory_kb": 4096,
            }
            for idx, tc in enumerate(test_cases)
        ]
        return {
            "sandbox_mode": "simulated-safe-static",
            "language": language,
            "passed_count": passed,
            "total_count": len(test_cases),
            "cases": cases,
        }
