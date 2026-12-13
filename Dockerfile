FROM eclipse-temurin:17-jre-alpine@sha256:2b4113ae80e31f103b284dd3bc3e008add670cf8555417b5b289fa1128f2f0a3
WORKDIR /app
RUN addgroup -S -g 10001 app && adduser -S -u 10001 -G app app
ARG SERVICE
ARG PORT=8081
ARG SIMULATE_FAILURE=false
ENV SIMULATE_FAILURE=$SIMULATE_FAILURE
COPY --chown=10001:10001 ${SERVICE}/target/${SERVICE}-1.0.0.jar app.jar
USER 10001:10001
EXPOSE ${PORT}
ENTRYPOINT ["java","-jar","/app/app.jar"]
