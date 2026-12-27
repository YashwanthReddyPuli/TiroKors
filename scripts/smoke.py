"""Run against the disposable CI Compose stack only."""

import json
import os
from http.cookiejar import CookieJar
from urllib.request import HTTPCookieProcessor, Request, build_opener

client = build_opener(HTTPCookieProcessor(CookieJar()))


def call(path, body=None, **headers):
    req = Request(
        "http://127.0.0.1:8080/api/v1/" + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"X-TiroKors": "1", "Content-Type": "application/json", **headers},
    )
    with client.open(req, timeout=10) as response:
        return json.load(response)


if __name__ == "__main__":
    assert call("auth/login", {}, Authorization="Bearer " + os.environ["OWNER_TOKEN"])[
        "authenticated"
    ]
    assert call("auth/session")["authenticated"]
    data = dict(
        title="Data Science Intern", company="Synthetic CI", location="Mumbai, India"
    )
    saved = call("opportunities/import", data)
    assert saved["id"] == call("opportunities/import", data)["id"]
    assert call("opportunities?q=Synthetic")["total"] == 1
    assert not call("auth/logout", {})["authenticated"]
