import os
import sys

def check_openai_api_key(api_key: str):
    """Zkontroluje, zda je klíč OpenAI API platný a nastavený jako proměnná prostředí."""
    if not api_key:
        print("Chyba: Proměnná prostředí 'OPENAI_API_KEY' není nastavena.")
        print("Nastavte svůj API klíč pro OpenAI.")
        sys.exit(1)
    # Zde můžete přidat další ověření, pokud je potřeba

def get_data_dir(dir_name: str) -> str:
    """Vrátí absolutní cestu k adresáři s daty."""
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), dir_name)

def log_message(message: str, level: str = "INFO"):
    """Jednoduchá funkce pro logování zpráv s časovým razítkem."""
    import datetime
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")