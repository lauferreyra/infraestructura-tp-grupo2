# Imagen oficial de Python
FROM python:3.11-slim

# Directorio de trabajo del contenedor
WORKDIR /app

# Copiar e instalar dependencias
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt

# Copiar el código Python
COPY src/ ./src/

# Comando que ejecutará el contenedor
CMD ["python", "src/procesar.py"]