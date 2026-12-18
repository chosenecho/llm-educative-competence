import io
import json
import unittest
from unittest.mock import Mock, patch

from testkit.model import ModelServer, BudgetExceeded


class RelayTests(unittest.TestCase):
    def setUp(self):
        self.server = ModelServer({'model': dict(gateway='http://localhost/v1', route='test',
                                                gateway_key='test', budget_tokens=80000, max_tokens=128)}, 'relay')
        self.addCleanup(self.server.close)

    def send(self, value, stream=True, status=200):
        data = json.dumps(value).encode()
        response = io.BytesIO(b'data: ' + data + b'\n\ndata: [DONE]\n\n' if stream else data)
        response.status = status
        response.getheader = lambda key, default: default
        handler = Mock(wfile=io.BytesIO())
        with patch('testkit.model.http.client.HTTPConnection') as client:
            client.return_value.getresponse.return_value = response
            self.server._relay(handler, dict(_offered={'activity_read'}, stream=stream, messages=[]))
        return handler.wfile.getvalue()

    def test_no_usage_still_delivers_and_budgets_two_replies(self):
        for stream in [True, False]:
            answer = {'choices': [{'delta' if stream else 'message': {'content':'OK'}, 'finish_reason':'stop'}]}
            self.assertIn(b'OK', self.send(answer, stream))
            self.assertEqual([], self.server.errors)
        self.assertGreater(self.server.estimated_tokens, 0)
        self.assertEqual(self.server.usage['total_tokens'], 0)
        self.server.cfg['model']['budget_tokens'] = self.server.estimated_tokens
        with self.assertRaises(BudgetExceeded):
            self.send(answer)

    def test_stream_error_remains_an_error(self):
        self.send({'error':{'code':'concurrency_limit','message':'HTTP 429'}})
        self.assertIn('concurrency_limit', self.server.errors[0])
        self.assertFalse(self.server.finished)

    def test_http_error_not_masked(self):
        self.send({}, False, 429)
        self.assertEqual(['gateway HTTP 429'], self.server.errors)
        self.assertEqual(self.server.estimated_tokens, 0)

    def test_metered_reply_and_blocked_tool(self):
        self.server.allowed_tools = {'activity_read'}
        choice = {'message': {'tool_calls': [{'function': {'name': 'glob'}}]}, 'finish_reason':'tool_calls'}
        result = self.send({'choices': [choice], 'usage': {'total_tokens': 18}}, False)
        self.assertNotIn(b'glob', result)
        self.assertEqual(self.server.errors, ['blocked disallowed tool call: glob'])
        self.assertEqual(self.server.usage['total_tokens'], 18)
        self.assertEqual(self.server.estimated_tokens, 0)
