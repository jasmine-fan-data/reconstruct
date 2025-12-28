# 1、模板本地测试

#curl -X POST http://127.0.0.1:8000/runtime/graph/execute \
#  -H "Content-Type: application/json" \
#  -d @test_template_v2.json

curl -X POST http://127.0.0.1:8000/runtime/graph/execute \
  -H "Content-Type: application/json" \
  -d @test_template_v2.json | jq '.'

# 2、模板线上测试

#curl -X POST http://172.18.132.71:8000/runtime/graph/execute \
#  -H "Content-Type: application/json" \
#  -d @test_template_v2.json

#curl -X POST http://172.18.132.71:8000/runtime/graph/execute \
#  -H "Content-Type: application/json" \
#  -d @test_template_v2.json | jq '.'

# 3、算子本地测试

#curl -X POST http://127.0.0.1:8000/runtime/operator/execute \
#  -H "Content-Type: application/json" \
#  -d @test_operators.json

#curl -X POST http://127.0.0.1:8000/runtime/operator/execute \
#  -H "Content-Type: application/json" \
#  -d @test_operators.json | jq '.'

# 3、算子线上测试

#curl -X POST http://172.18.132.71:8000/runtime/operator/execute \
#  -H "Content-Type: application/json" \
#  -d @test_operators.json

#curl -X POST http://172.18.132.71:8000/runtime/operator/execute \
#  -H "Content-Type: application/json" \
#  -d @test_operators.json | jq '.'