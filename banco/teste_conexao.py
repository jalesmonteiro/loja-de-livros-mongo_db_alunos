import os

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()


def testar_conexao():
    uri = os.environ.get("MONGO_URI", "").strip()
    if not uri or "<" in uri or ">" in uri:
        raise ValueError("Configure uma URI MongoDB válida em MONGO_URI.")

    with MongoClient(uri, serverSelectionTimeoutMS=5000) as client:
        client.admin.command("ping")
    print("Conexão com o MongoDB estabelecida com sucesso.")


if __name__ == "__main__":
    testar_conexao()
