from app.services.gemini_service import GeminiService


gemini = GeminiService()
response = gemini.generate_json("Say Hello in one sentence.")
print(response)
