# 评委提供基础镜像时，用 --build-arg BASE_IMAGE=<评委镜像> 覆盖默认值。
ARG BASE_IMAGE=python:3.11-slim
FROM ${BASE_IMAGE}

WORKDIR /app
COPY src ./src
COPY docker_entrypoint.py run_official_demo.py ./

# 本项目只依赖 Python 标准库，不需要联网安装第三方包。
ENV PYTHONUNBUFFERED=1
ENV INPUT_DIR=/input
ENV OUTPUT_DIR=/output

ENTRYPOINT ["python3", "/app/docker_entrypoint.py"]
