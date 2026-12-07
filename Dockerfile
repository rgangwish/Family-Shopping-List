# Einkaufsliste – family shopping list. No pip dependencies; all data lives in /data (mount it!).
#   docker build -t einkaufsliste .
#   docker run -d -p 8000:8000 -e APP_PIN=1234 -v einkaufsliste-data:/data einkaufsliste
#   demo:  docker run --rm -p 8000:8000 -e DEMO=1 einkaufsliste
FROM python:3.12-slim
WORKDIR /app
COPY . /app
RUN useradd --system --home /app einkauf && mkdir -p /data && chown -R einkauf:einkauf /app /data
USER einkauf
VOLUME /data
ENV PORT=8000 DATA_DIR=/data
EXPOSE 8000
HEALTHCHECK --interval=60s --timeout=5s CMD python3 -c "import urllib.request,sys;sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/auth',timeout=4).status==200 else 1)" || exit 1
CMD ["python3", "app.py"]
