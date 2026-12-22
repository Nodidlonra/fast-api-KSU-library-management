from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Kisii University Library API"
    api_prefix: str = "/v1"
    database_url: str = "sqlite:///./kisii_library.db"
    jwt_secret: str = "CHANGE_THIS_DEVELOPMENT_SECRET_BEFORE_DEPLOYMENT"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60
    fine_per_day: float = 10.0
    loan_period_days: int = 14
    max_renewals: int = 2
    librarian_email: str = ""
    librarian_password: str = ""
    librarian_reg_no: str = "LIB/0001"
    librarian_name: str = "Library Administrator"
    isbn_lookup_url: str = "https://openlibrary.org/api/books"
    student_registry_url: str = ""
    mpesa_mode: str = "mock"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
