# FROM python:3.11.4
# WORKDIR /highlight-detection
# COPY . .
# COPY example.env .env
# RUN apt-get -y update
# RUN apt-get -y --fix-missing upgrade
# RUN apt-get install -y --no-install-recommends ffmpeg
# RUN pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121
# RUN pip install -r requirements-latest.txt --use-deprecated=legacy-resolver

FROM pytorch/pytorch:2.3.1-cuda12.1-cudnn8-runtime

ENV KMP_DUPLICATE_LIB_OK=TRUE
ENV OPENCV_LOG_LEVEL=FATAL

WORKDIR /highlight-detection
COPY . .
COPY example.env .env
RUN apt-get -y update
RUN apt-get -y --fix-missing upgrade
RUN apt-get install -y --no-install-recommends ffmpeg
# RUN pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121
RUN pip install -r requirements-latest.txt --use-deprecated=legacy-resolver