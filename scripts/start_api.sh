#!/bin/sh
exec fastapi run api/main.py --host 0.0.0.0 --port "${PORT:-10000}"