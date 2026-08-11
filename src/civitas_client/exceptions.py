class CivitasClientError(Exception):
    """Eccezione base per tutti gli errori del client Civitas."""
    pass

class AuthenticationError(CivitasClientError):
    """Sollevata quando le credenziali o la API Key non sono valide o sono scadute."""
    pass

class ApiError(CivitasClientError):
    """Sollevata quando l'API backend restituisce un errore HTTP."""
    def __init__(self, status_code: int, message: str, response_data: any = None):
        super().__init__(f"[{status_code}] {message}")
        self.status_code = status_code
        self.message = message
        self.response_data = response_data

class ValidationError(CivitasClientError):
    """Sollevata quando i dati di input non superano la validazione locale."""
    pass
