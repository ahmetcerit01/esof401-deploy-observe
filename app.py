"""Small observable converter; a single process keeps the metric registry consistent."""
import json
import logging
import math
import os
import time
import uuid
from pathlib import Path
from flask import Flask, Response, g, jsonify, render_template, request
from prometheus_client import CollectorRegistry, Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST

class JsonFormatter(logging.Formatter):
    def format(self, record):
        return json.dumps({"timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
                           "level": record.levelname, "service": "converter",
                           "student": os.getenv("STUDENT_NAME", "Ahmet Cerit"),
                           "student_id": os.getenv("STUDENT_ID", "20222022434"),
                           "message": record.getMessage(),
                           **getattr(record, "fields", {})})

def create_app():
    app = Flask(__name__)
    app.config["STUDENT_NAME"] = os.getenv("STUDENT_NAME", "Ahmet Cerit")
    app.config["STUDENT_ID"] = os.getenv("STUDENT_ID", "20222022434")
    logger = logging.getLogger("converter")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()
    handlers = [logging.StreamHandler()]
    if path := os.getenv("LOG_FILE"):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(path))
    for handler in handlers:
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
    registry = CollectorRegistry()
    counter = Counter("http_requests_total", "Completed HTTP requests", ["route", "method", "status"], registry=registry)
    latency = Histogram("http_request_duration_seconds", "HTTP request duration", ["route"],
                        buckets=(.005,.01,.025,.05,.1,.25,.5,1,2), registry=registry)
    @app.before_request
    def begin():
        g.started = time.perf_counter()
        g.request_id = uuid.uuid4().hex
    @app.after_request
    def record(response):
        response.headers["X-Request-ID"] = g.request_id
        if request.endpoint != "metrics":
            route = request.url_rule.rule if request.url_rule else "unmatched"
            elapsed = time.perf_counter() - g.started
            counter.labels(route, request.method, str(response.status_code)).inc()
            latency.labels(route).observe(elapsed)
            level = logging.ERROR if response.status_code >= 500 else logging.WARNING if response.status_code >= 400 else logging.INFO
            logger.log(level, "request_completed", extra={"fields": {
                "request_id": g.request_id, "route": route, "method": request.method,
                "status": response.status_code, "duration_ms": round(elapsed * 1000, 2)}})
        return response
    @app.get("/")
    def index():
        return render_template("index.html", student=app.config["STUDENT_NAME"], student_id=app.config["STUDENT_ID"])
    @app.get("/health")
    def health():
        return jsonify(status="ok", service="converter", student=app.config["STUDENT_NAME"], student_id=app.config["STUDENT_ID"])
    @app.get("/api/convert")
    def convert():
        try:
            value = float(request.args.get("value", ""))
            delay = int(request.args.get("delay_ms", "0"))
            if not math.isfinite(value) or not 0 <= delay <= 1000:
                raise ValueError
        except (ValueError, OverflowError):
            return jsonify(error="Use a finite numeric value and delay_ms between 0 and 1000."), 400
        operations = {"c_to_f": (lambda x: x * 9 / 5 + 32, "F"), "f_to_c": (lambda x: (x - 32) * 5 / 9, "C"),
                      "km_to_mi": (lambda x: x / 1.609344, "mi"), "mi_to_km": (lambda x: x * 1.609344, "km")}
        unit = request.args.get("unit", "c_to_f")
        if unit not in operations:
            return jsonify(error="Unsupported conversion.", allowed=list(operations)), 400
        time.sleep(delay / 1000)
        if request.args.get("simulate_error") == "1" and os.getenv("ENABLE_DEMO_ERRORS", "false").lower() == "true":
            return jsonify(error="Controlled demonstration failure; no external dependency was called."), 503
        function, output_unit = operations[unit]
        result = function(value)
        if not math.isfinite(result):
            return jsonify(error="Conversion result is outside the finite numeric range."), 400
        return jsonify(input=value, conversion=unit, result=round(result, 6), unit=output_unit)
    @app.get("/metrics")
    def metrics():
        return Response(generate_latest(registry), content_type=CONTENT_TYPE_LATEST)
    logger.info("application_started")
    return app

app = create_app()
