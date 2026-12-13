#!/bin/sh
exec streamlit run ui/app.py --server.address 0.0.0.0 --server.port "${PORT:-10000}" --browser.gatherUsageStats false