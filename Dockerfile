# The demo and the landing page, in one small image.
FROM python:3.13-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY examples ./examples
COPY site ./site
RUN pip install --no-cache-dir .
EXPOSE 8000
# The site on 8000; `docker run ... python examples/demo.py` for the demo.
CMD ["python", "-m", "http.server", "8000", "-d", "site"]
