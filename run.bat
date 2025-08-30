@echo off
rem Nastavi cestu ke slozce s projektem
cd /d "%~dp0"

echo Kontrola virtualniho prostredi...
if not exist venv (
echo Virtualni prostredi neexistuje, probiha vytvareni...
python -m venv venv
)

rem Aktivuje virtualni prostredi
call venv\Scripts\activate

echo Virtualni prostredi aktivovano.
echo Kontrola a instalace potrebnych balicku...
pip install -r requirements.md || (
echo Instalace balicku z requirements.md selhala.
echo Zkuste rucni instalaci...
pip install fastapi "uvicorn[standard]" langchain langchain-openai langchain-community python-dotenv
)

echo Kontrola a vytvoreni datovych slozek...
if not exist data\raw_documents (
echo Vytvoreni slozky: data\raw_documents
mkdir data\raw_documents
)

echo Spousteni FastAPI serveru...
rem Spusti server z korenoveho adresare, cimz vyresi chyby importu
uvicorn src.main:app --reload

rem Pozastavi skript, aby se zabranilo okamzitemu ukonceni po chybe
pause