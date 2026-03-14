import os

import grpc

_API_KEY = os.environ.get("FLIGHT_SERVICE_API_KEY", "")


def _abort_handler(request, context):
    context.abort(grpc.StatusCode.UNAUTHENTICATED, "Missing or invalid API key")


_terminator = grpc.unary_unary_rpc_method_handler(_abort_handler)


class AuthInterceptor(grpc.ServerInterceptor):
    def intercept_service(self, continuation, handler_call_details):
        want = _API_KEY
        if not want:
            return _terminator
        metadata = handler_call_details.invocation_metadata or ()
        for key, value in metadata:
            if key == "x-api-key":
                if value == want:
                    return continuation(handler_call_details)
                break
        return _terminator
