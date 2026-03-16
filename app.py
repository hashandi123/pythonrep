from flask import Flask, jsonify, request

app = Flask(__name__)

@app.route('/')
def home():
    return "Welcome to the Flask API!"

@app.route('/health', methods=['GET'])
def health_check():
    return jsonify(status='healthy'), 200

@app.route('/data', methods=['GET'])
def get_data():
    data = {'message': 'Here is your data!'}
    return jsonify(data), 200

@app.route('/echo', methods=['POST'])
def echo():
    content = request.json
    return jsonify(content), 200

if __name__ == '__main__':
    app.run(debug=True)