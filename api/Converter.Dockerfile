FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends libreoffice-writer && rm -rf /var/lib/apt/lists/* && mkdir /jobs && chown 10001 /jobs
ENV HOME=/tmp
COPY converter.py /converter.py
USER 10001
CMD ["python","/converter.py"]
