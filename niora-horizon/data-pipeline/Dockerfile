FROM python:3.10-slim

WORKDIR /opt/dagster/app

COPY requirements.txt .
RUN pip install -r requirements.txt

# Copy dagster workspace config
COPY . .

# Set Dagster Home
ENV DAGSTER_HOME=/opt/dagster/app

EXPOSE 3000

CMD ["dagster", "dev", "-h", "0.0.0.0", "-p", "3000"]