FROM python:3.12-slim
WORKDIR /app
# CPU-only PyTorch for sentence-transformers (the CUDA build is several GB bigger)
RUN pip install --no-cache-dir "torch==2.15.*" --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Bake the embedding model into the image so the container needs no internet
RUN python -c "from sentence_transformers import SentenceTransformer as S; S('sentence-transformers/all-MiniLM-L6-v2')"
ENV HF_HUB_OFFLINE=1
COPY policies ./policies
COPY *.py ./
EXPOSE 8080 9100
CMD ["python", "app.py"]
