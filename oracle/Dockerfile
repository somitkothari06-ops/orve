# ORVE single-service image: build the React frontend, then serve it + the API
# from one FastAPI process. One container, one public URL, no CORS.

# --- stage 1: build the frontend -------------------------------------------
FROM node:20-slim AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# --- stage 2: python backend that serves the built frontend ----------------
FROM python:3.12-slim AS backend
WORKDIR /app

# install backend deps first (better layer caching)
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# backend source
COPY backend/ ./

# the built SPA goes where main.py looks for it (backend/app/static)
COPY --from=frontend /frontend/dist ./app/static

# Render provides $PORT; default to 8000 locally.
ENV PORT=8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
