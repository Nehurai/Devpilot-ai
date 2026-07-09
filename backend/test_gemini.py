from app.services.gemini_service import GeminiService


if __name__ == "__main__":
    gemini = GeminiService()
    response = gemini.generate_json("Say Hello in one sentence.")
    print(response)
