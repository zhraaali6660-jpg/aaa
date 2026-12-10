# 🌿 Grid Plant

Streamlit app: take or upload a plant photo, get the plant name, light, water, soil,
fertilizer, temperature, humidity, pet safety, and beginner tips (Arabic / English).

## Run locally
```bash
pip install -r requirements.txt
mkdir -p .streamlit
cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # then put your key inside
streamlit run app.py
```

## Deploy (free) on Streamlit Community Cloud
1. Push this folder to a GitHub repo (do NOT commit secrets.toml).
2. On share.streamlit.io choose the repo and `app.py`.
3. In App settings → Secrets paste: `ANTHROPIC_API_KEY = "sk-ant-..."`

## Change the model
Edit `MODEL` at the top of `app.py`.
