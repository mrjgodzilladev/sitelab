"""Run untrusted HTML analysis with OS resource limits on Linux."""

import json
import resource
import sys

from .analyzers import analyze
from .fetcher import BODY_LIMIT, Document


def main():
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024**2, 256 * 1024**2))
    resource.setrlimit(resource.RLIMIT_CPU, (4, 5))
    metadata = json.loads(sys.stdin.buffer.readline(140_000))
    body = sys.stdin.buffer.read(BODY_LIMIT + 1)
    if len(body) > BODY_LIMIT:
        raise ValueError("Documento acima do limite")
    print(json.dumps(analyze(Document(**metadata, body=body)), ensure_ascii=True))


if __name__ == "__main__":
    main()
