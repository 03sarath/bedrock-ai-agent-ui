import os
import uuid
import requests
from flask import Flask, render_template, request, jsonify

app = Flask(__name__)
app.secret_key = os.environ.get('FLASK_SECRET_KEY', 'bedrock-agent-ui-secret')

# Set via environment variable: export API_GATEWAY_URL=https://<id>.execute-api.<region>.amazonaws.com/prod/invoke
API_GATEWAY_URL = os.environ.get('API_GATEWAY_URL', 'https://3yidq9pgg2.execute-api.us-east-1.amazonaws.com/default/genai-app-may26')

DEFAULT_ALIAS_ID = 'TSTALIASID'


@app.route('/')
def index():
    return render_template('index.html', default_alias_id=DEFAULT_ALIAS_ID)


@app.route('/new_session', methods=['POST'])
def new_session():
    session_id = str(uuid.uuid4())
    return jsonify({'session_id': session_id})


@app.route('/chat', methods=['POST'])
def chat():
    data = request.get_json()
    query = data.get('query', '').strip()
    session_id = data.get('session_id', '').strip()
    agent_id = data.get('agent_id', '').strip()
    alias_id = data.get('alias_id', DEFAULT_ALIAS_ID).strip()
    enable_trace = data.get('enable_trace', False)

    if not query:
        return jsonify({'error': 'Query cannot be empty.'}), 400
    if not session_id:
        return jsonify({'error': 'Session ID is required.'}), 400
    if not agent_id:
        return jsonify({'error': 'Agent ID is required.'}), 400

    payload = {
        'query': query,
        'session_id': session_id,
        'agent_id': agent_id,
        'alias_id': alias_id,
        'enable_trace': enable_trace,
        'session_state': {}
    }

    try:
        resp = requests.post(API_GATEWAY_URL, json=payload, timeout=60)
        resp.raise_for_status()
        result = resp.json()
        return jsonify({
            'response': result.get('response', 'No response received.'),
            'session_id': session_id
        })
    except requests.exceptions.Timeout:
        return jsonify({'error': 'Request timed out. The agent took too long to respond.'}), 504
    except requests.exceptions.ConnectionError:
        return jsonify({'error': 'Could not connect to API Gateway. Check that API_GATEWAY_URL is set correctly.'}), 502
    except requests.exceptions.HTTPError as e:
        error_body = {}
        try:
            error_body = e.response.json()
        except Exception:
            pass
        return jsonify({'error': error_body.get('error', str(e))}), e.response.status_code
    except Exception as e:
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    app.run(debug=True, port=5000)
