curl -X POST http://127.0.0.1:8000/runtime/graph/execute \
  -H "Content-Type: application/json" \
  -d @langgraph_flow.json

#curl -X POST http://127.0.0.1:8000/runtime/graph/execute \
#  -H "Content-Type: application/json" \
#  -d @langgraph_flow.json | jq '.'

#curl -X POST http://127.0.0.1:8000/runtime/graph/execute \
#  -H "Content-Type: application/json" \
#  -d @langgraph_flow_no_query_rewriter

#curl -X POST http://127.0.0.1:8000/runtime/graph/execute \
#  -H "Content-Type: application/json" \
#  -d @langgraph_flow_no_query_rewriter | jq '.'

#curl -X POST http://172.18.132.71:8000/runtime/graph/execute \
#  -H "Content-Type: application/json" \
#  -d @langgraph_flow.json

#curl -X POST http://172.18.132.71:8000/runtime/graph/execute \
#  -H "Content-Type: application/json" \
#  -d @langgraph_flow.json | jq '.'


