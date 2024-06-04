FROM python:3.11.4
WORKDIR /highlight-detection
COPY . .
COPY example.env .env
RUN apt-get -y update
RUN apt-get -y --fix-missing upgrade
RUN apt-get install -y --no-install-recommends ffmpeg
RUN pip install -r requirements-latest.txt --use-deprecated=legacy-resolver