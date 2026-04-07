# 1、模板本地测试

#curl -X POST http://127.0.0.1:8000/runtime/graph/execute \
#  -H "Content-Type: application/json" \
#  -d @test_knowledge_template_v1.json

#curl -X POST http://127.0.0.1:8000/runtime/graph/execute \
#  -H "Content-Type: application/json" \
#  -d @test_knowledge_template_v1.json | jq '.'

curl -X POST http://127.0.0.1:8000/runtime/graph/execute \
  -H "Content-Type: application/json" \
  -d @test_knowledge_template_v1.json > response.txt

# 2、算子本地测试

#curl -X POST http://127.0.0.1:8000/runtime/operator/execute \
#  -H "Content-Type: application/json" \
#  -d @test_operators.json

#curl -X POST http://127.0.0.1:8000/runtime/operator/execute \
#  -H "Content-Type: application/json" \
#  -d @test_operators.json | jq '.'