from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is not None:
        if isinstance(response.data, dict):
            if 'detail' in response.data and len(response.data) == 1:
                return Response(
                    {'detail': str(response.data['detail'])},
                    status=response.status_code,
                )
            if 'non_field_errors' in response.data:
                return Response(
                    {'error': str(response.data['non_field_errors'][0])},
                    status=response.status_code,
                )
            errors = []
            for field, messages in response.data.items():
                if isinstance(messages, list):
                    errors.append(f'{field}: {messages[0]}')
                else:
                    errors.append(f'{field}: {messages}')
            return Response(
                {'error': '; '.join(errors)},
                status=response.status_code,
            )
    return response
