FROM python:3.12-slim

WORKDIR /app
COPY rag ./rag
COPY data ./data
COPY README.md pyproject.toml ./

# Smoke-check at build time: the evaluation must run offline.
RUN python -m rag eval > /dev/null

EXPOSE 8000
ENTRYPOINT ["python", "-m", "rag"]
CMD ["ask", "How many hours per week can a Werkstudent work during the semester?"]
