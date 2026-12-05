# Deployment Guide

## Prerequisites

- Python 3.10+
- MongoDB (or compatible database)
- Backend API running (FastAPI)

## Backend Setup

1. Navigate to backend directory:
   ```bash
   cd backend
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Configure environment variables:
   ```bash
   cp .env.example .env
   # Edit .env with your configuration
   ```

4. Start the backend:
   ```bash
   uvicorn app.main:app --reload
   ```

## Frontend Setup

1. Navigate to frontend directory:
   ```bash
   cd frontend
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Configure environment variables:
   ```bash
   cp .env.example .env
   # Edit .env with your API URL
   ```

4. Start the frontend:
   ```bash
   streamlit run app.py
   ```

## Streamlit Cloud Deployment

1. Push your code to GitHub
2. Go to [share.streamlit.io](https://share.streamlit.io)
3. Connect your GitHub repository
4. Select the `frontend` directory
5. Set environment variables:
   - `API_URL`: Your backend API URL
   - Any other required configuration
6. Deploy!

## Environment Variables

### Frontend (.env)
```
API_URL=http://localhost:8000/api
```

### Backend (.env)
```
MONGODB_URI=mongodb://localhost:27017
DATABASE_NAME=devops_monitor_pro
SECRET_KEY=your-secret-key
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
ALLOWED_ORIGINS=https://your-frontend.com,http://localhost:8501
FRONTEND_URL=https://your-frontend.com
BACKEND_URL=https://your-backend.com
TRUSTED_PROXY=false
RATE_LIMIT_STORAGE_URI=memory://
RATE_LIMIT_LOGIN=5/minute
RATE_LIMIT_SIGNUP=3/minute
RATE_LIMIT_CHECK_EMAIL=10/minute
RATE_LIMIT_REFRESH=20/minute
SMTP_ENABLED=true
SMTP_SERVER=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your-email@gmail.com
SMTP_PASSWORD=your-app-password
SMTP_FROM_EMAIL=your-email@gmail.com
SMTP_FROM_NAME=DevOps Monitor Pro
```

**Production CORS Note**: In production (`ENVIRONMENT=production`), the app will refuse to start if `ALLOWED_ORIGINS` is empty or contains `*`. Always set explicit origins.

### Rate Limiting Configuration

The app uses `slowapi` for rate limiting. By default, it uses in-memory storage (`memory://`), which is **per uvicorn worker**. For production with multiple workers:

- **Single worker**: Use `memory://` (default) - limits are shared across all requests
- **Multiple workers**: Use Redis (`redis://localhost:6379`) to share limits across workers

Set `RATE_LIMIT_STORAGE_URI` in your `.env`:
```
# For single worker (default)
RATE_LIMIT_STORAGE_URI=memory://

# For multiple workers with Redis
RATE_LIMIT_STORAGE_URI=redis://localhost:6379/0
```

### Trusted Proxy Configuration

If your app runs behind a reverse proxy (nginx, load balancer), set `TRUSTED_PROXY=true` to use the `X-Forwarded-For` header for client IP detection:

```
TRUSTED_PROXY=true
```

**Security Note**: Only enable this if you control the proxy and it properly sets `X-Forwarded-For`. Never enable it if clients can directly access your backend.

## HTTPS Deployment (Recommended for Production)

The app must run behind HTTPS in production. Here's an example nginx configuration:

```nginx
server {
    listen 80;
    server_name your-domain.com;
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com;

    ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;

    # Security headers
    add_header X-Frame-Options DENY;
    add_header X-Content-Type-Options nosniff;
    add_header X-XSS-Protection "1; mode=block";
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains";

    location / {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Port $server_port;
    }
}
```

**Important**: Set `TRUSTED_PROXY=true` in your `.env` when using nginx, so the app can correctly identify client IPs from `X-Forwarded-For`.

## Testing

1. **New User Signup**: Test registration with strong password
2. **Login**: Test login with valid credentials
3. **Wrong Password**: Test incorrect password error message
4. **Unregistered Account**: Test "Invalid email or password" message (generic for security)
5. **Logout**: Test logout functionality
6. **Mobile View**: Test responsive layout on mobile devices

## Troubleshooting

- **Connection Error**: Ensure backend is running and API_URL is correct
- **Authentication Error**: Check SECRET_KEY and token configuration
- **Database Error**: Verify MongoDB connection string
- **3D Not Loading**: Check internet connection for Three.js CDN
- **Rate Limiting**: If you see 429 errors, wait a minute or adjust RATE_LIMIT_* settings
