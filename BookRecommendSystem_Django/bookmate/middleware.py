# -*- coding: utf-8 -*-
from bookmate import runtime


class RequestCountMiddleware:
    """统计本次进程处理的请求数，供自定义后台页展示。"""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        runtime.bump()
        return self.get_response(request)
