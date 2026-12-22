def load_dotenv_if_available() -> None:
    # Carrega .env sem tornar python-dotenv uma dependência obrigatória.
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
