import json
import logging
import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)

bedrock_agent_runtime_client = boto3.client('bedrock-agent-runtime')

CORS_HEADERS = {
    'Content-Type': 'application/json',
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Headers': 'Content-Type',
    'Access-Control-Allow-Methods': 'OPTIONS,POST'
}


def invoke_agent(query: str, session_id: str, agent_id: str, alias_id: str,
                 enable_trace: bool = False, session_state: dict = None) -> str:
    if not session_state:
        session_state = {}

    agent_response = bedrock_agent_runtime_client.invoke_agent(
        inputText=query,
        agentId=agent_id,
        agentAliasId=alias_id,
        sessionId=session_id,
        enableTrace=enable_trace,
        endSession=False,
        sessionState=session_state
    )

    event_stream = agent_response['completion']
    for event in event_stream:
        if 'chunk' in event:
            return event['chunk']['bytes'].decode('utf-8')
        elif 'trace' in event:
            if enable_trace:
                logger.info(json.dumps(event['trace'], indent=2))
        else:
            raise ValueError(f"Unexpected event type: {list(event.keys())}")

    return "No response received from agent."


def lambda_handler(event, context):
    # Handle CORS preflight
    if event.get('httpMethod') == 'OPTIONS':
        return {'statusCode': 200, 'headers': CORS_HEADERS, 'body': ''}

    try:
        body = event.get('body', '{}')
        if isinstance(body, str):
            body = json.loads(body)

        query = body.get('query', '').strip()
        session_id = body.get('session_id', '')
        agent_id = body.get('agent_id', '')
        alias_id = body.get('alias_id', 'TSTALIASID')
        enable_trace = body.get('enable_trace', False)
        session_state = body.get('session_state', {})

        if not query:
            return {
                'statusCode': 400,
                'headers': CORS_HEADERS,
                'body': json.dumps({'error': 'query is required'})
            }
        if not session_id:
            return {
                'statusCode': 400,
                'headers': CORS_HEADERS,
                'body': json.dumps({'error': 'session_id is required'})
            }
        if not agent_id:
            return {
                'statusCode': 400,
                'headers': CORS_HEADERS,
                'body': json.dumps({'error': 'agent_id is required'})
            }

        logger.info(f"Invoking agent {agent_id} (alias: {alias_id}), session: {session_id}")
        response_text = invoke_agent(query, session_id, agent_id, alias_id, enable_trace, session_state)

        return {
            'statusCode': 200,
            'headers': CORS_HEADERS,
            'body': json.dumps({
                'response': response_text,
                'session_id': session_id
            })
        }

    except bedrock_agent_runtime_client.exceptions.ResourceNotFoundException as e:
        logger.error(f"Agent not found: {e}")
        return {
            'statusCode': 404,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': f'Agent not found: {str(e)}'})
        }
    except Exception as e:
        logger.error(f"Error invoking agent: {e}", exc_info=True)
        return {
            'statusCode': 500,
            'headers': CORS_HEADERS,
            'body': json.dumps({'error': str(e)})
        }
