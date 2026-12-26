FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /build
COPY pom.xml ./
COPY src ./src
COPY sloy/app/static ./sloy/app/static
RUN mvn -B -ntp package

FROM eclipse-temurin:21-jre-noble AS runtime
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-venv fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 10001 sloy \
    && useradd --system --uid 10001 --gid 10001 --no-create-home sloy \
    && install -d -o sloy -g sloy /var/lib/sloy

WORKDIR /app
COPY sloy/requirements-geometry.txt ./
RUN python3 -m venv /opt/sloy-venv \
    && /opt/sloy-venv/bin/pip install --no-cache-dir -r requirements-geometry.txt
COPY sloy/app ./sloy/app
COPY sloy/worker ./sloy/worker
COPY docker/set-meshy-key.sh ./set-meshy-key.sh

ENV SLOY_PYTHON=/opt/sloy-venv/bin/python \
    PYTHONDONTWRITEBYTECODE=1 \
    SLOY_DATA=/var/lib/sloy \
    SLOY_SETTINGS=/var/lib/sloy/settings.json \
    SERVER_ADDRESS=0.0.0.0
USER sloy
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/sloy-site.jar"]

FROM runtime AS runtime-local
COPY target/docker/sloy-site-0.1.0.jar ./sloy-site.jar

FROM runtime AS runtime-source
COPY --from=build /build/target/sloy-site-0.1.0.jar ./sloy-site.jar
