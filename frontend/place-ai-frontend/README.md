# Place AI Frontend

React + Vite frontend for the existing FastAPI Place Discovery backend.

## Run locally

1. Keep your FastAPI backend running on `http://127.0.0.1:8000`.
2. Open a terminal in this frontend folder.
3. Install dependencies:
   ```bash
   npm install
   ```
4. Copy `.env.example` to `.env` and adjust values if needed:
   ```env
   VITE_API_BASE_URL=http://127.0.0.1:8000
   VITE_USER_ID=1
   ```
5. Start the frontend:
   ```bash
   npm run dev
   ```
6. Open `http://localhost:5173`.

## Backend endpoints used

- `GET /conversations/{user_id}`
- `POST /conversations`
- `GET /conversations/{conversation_id}/messages`
- `POST /chat` (streamed `text/plain` response)

## Notes

- This first version uses `VITE_USER_ID=1` as a temporary user selection. Authentication is not implemented yet.
- The Earth uses public texture images hosted by the Three.js examples site; an internet connection is needed to load them.
- If the browser blocks API requests, configure CORS in FastAPI to allow `http://localhost:5173`.
