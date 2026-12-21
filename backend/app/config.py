from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://animora:animora@localhost:5432/animora"
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    frontend_url: str = "http://localhost:3000"
    runway_api_key: str = ""
    runway_api_url: str = "https://api.dev.runwayml.com/v1/image_to_video"
    elevenlabs_api_key: str = ""
    elevenlabs_voice_id: str = "21m00Tcm4TlvDq8ikWAM"
    replicate_api_token: str = ""
    replicate_model: str = "damo-vilab/text-to-video-ms-1.7b"
    replicate_talking_model: str = ""
    s3_endpoint: str = ""
    s3_bucket: str = ""
    s3_access_key: str = ""
    s3_secret_key: str = ""
    s3_region: str = "us-east-1"
    redis_url: str = "redis://localhost:6379/0"

    class Config:
        env_file = ".env"

settings = Settings()
