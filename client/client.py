"""Cliente de ejemplo: lista, crea y elimina únicamente su envío de prueba."""
import asyncio
import getpass
import os
from datetime import date
from uuid import uuid4

import httpx


async def main():
    base_url = os.getenv("CONTROLPACK_API_URL", "http://127.0.0.1:5000/api/v1").rstrip("/")
    email = os.getenv("CONTROLPACK_EMAIL") or input("Email: ").strip()
    password = os.getenv("CONTROLPACK_PASSWORD") or getpass.getpass("Contraseña: ")
    data = {"codigo": "CP" + uuid4().hex[:12], "destinatario": "Cliente de prueba",
            "ciudad": "Madrid", "estado": "Preparado", "fecha": date.today().isoformat()}
    async with httpx.AsyncClient(auth=(email, password), timeout=15) as client:
        try:
            response = await client.get(f"{base_url}/envios")
            response.raise_for_status()
            print("Envíos:", response.json())
            response = await client.post(f"{base_url}/envios", json=data)
            response.raise_for_status()
            created = response.json()
            print("Envío de prueba creado:", created)
            response = await client.delete(f"{base_url}/envios/{created['id']}")
            response.raise_for_status()
            print(response.json())
        except httpx.HTTPStatusError as error:
            print(f"Error HTTP {error.response.status_code}:", error.response.text)
        except httpx.RequestError:
            print("No se pudo conectar con ControlPack. Comprueba que el servidor esté arrancado.")


if __name__ == "__main__":
    asyncio.run(main())
