"""Optional paid transport. Only the explicit --live command sends a request."""
import argparse
import json
import os
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from reflex_decisions import Reflex
from .structured import LABELS, SCHEMA, provider


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def send(payload: dict) -> dict:
    endpoint = os.environ["OPENAI_BASE_URL"].rstrip("/") + "/chat/completions"
    if urlsplit(endpoint).scheme != "https":
        raise ValueError("use a trusted HTTPS endpoint")
    request = Request(endpoint, data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json",
                               "Authorization": "Bearer " + os.environ["OPENAI_API_KEY"]})
    with build_opener(NoRedirect).open(request, timeout=20) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="send one potentially billable request")
    if not parser.parse_args().live:
        parser.print_help()
        return
    x = {"topic": "invoice"}
    with Reflex() as lab:
        d = lab.register("desk", SCHEMA, LABELS)
        result = d.decide(x, lambda: provider(send, os.environ["OPENAI_MODEL"], x))
        print(result.source, result.label)


if __name__ == "__main__":
    main()
