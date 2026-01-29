curl -X POST "http://127.0.0.1:8000/runtime/build/operators_wheel" \
  -H "Content-Type: application/json" \
  -H "accept: application/json" \
  -d '{
    "build_version": "1.0.0",
    "operators": [
      {
        "code": "query_rewriter",
        "version": "1.0.0",
        "published_path": "operators/query_rewriter_1_0_0.zip"
      },
      {
        "code": "intent_classifier",
        "version": "1.0.0",
        "published_path": "operators/intent_classifier_1_0_0.zip"
      }
    ]
  }'