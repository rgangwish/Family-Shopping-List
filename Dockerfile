# Einkaufsliste – family shopping list. No pip dependencies; all data lives in /data (mount it!).
#   docker build -t einkaufsliste .
#   PIN=$(openssl rand -hex 6); echo "PIN: $PIN"        # keep it – it is not stored anywhere else
#   docker run -d -p 127.0.0.1:8000:8000 -e APP_PIN="$PIN" -v einkaufsliste-data:/data einkaufsliste
#   (publish on the LAN with -p 8000:8000 only behind a firewall / VPN)
#   demo:  docker run --rm -p 127.0.0.1:8000:8000 -e DEMO=1 einkaufsliste
# Base image pinned by digest; Dependabot (.github/dependabot.yml) opens a PR when a newer 3.12-slim is published.
FROM python:3.15-slim@sha256:b70a7fb3e60ceaf202ec9643be7d05cfddd334840ec58c54cda64242d743e41d
WORKDIR /app
COPY . /app
RUN useradd --system --home /app einkauf && mkdir -p /data && chown -R einkauf:einkauf /app /data
USER einkauf
VOLUME /data
ENV PORT=8000 DATA_DIR=/data
EXPOSE 8000
HEALTHCHECK --interval=60s --timeout=5s CMD python3 -c "import urllib.request,sys;sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/auth',timeout=4).status==200 else 1)" || exit 1
CMD ["python3", "app.py"]
