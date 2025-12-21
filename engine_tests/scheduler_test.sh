#curl -X POST http://127.0.0.1:8000/runtime/graph/execute \
#  -H "Content-Type: application/json" \
#  -d @test_template.json

#curl -X POST http://127.0.0.1:8000/runtime/graph/execute \
#  -H "Content-Type: application/json" \
#  -d @test_template.json | jq '.'

#curl -X POST http://172.18.132.71:8000/runtime/graph/execute \
#  -H "Content-Type: application/json" \
#  -d @test_template.json

#curl -X POST http://172.18.132.71:8000/runtime/graph/execute \
#  -H "Content-Type: application/json" \
#  -d @test_template.json | jq '.'

#curl -X POST http://127.0.0.1:8000/runtime/operator/execute \
#  -H "Content-Type: application/json" \
#  -d @test_operators.json

curl -X POST http://127.0.0.1:8000/runtime/operator/execute \
  -H "Content-Type: application/json" \
  -d @test_operators.json | jq '.'