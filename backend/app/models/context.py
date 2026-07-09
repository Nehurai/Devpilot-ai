from pydantic import BaseModel


class AgentContext(BaseModel):
    project_type: str = "FastAPI REST API"
    language: str = "Python"
    framework: str = "FastAPI"
    coding_style: str = "Small, typed modules with clear names and minimal dependencies"
    output_directory: str = "generated"
