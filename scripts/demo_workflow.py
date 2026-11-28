"""Run the fictional workflow against a running local Django server."""

import argparse
import getpass
import json
import re
from http.cookiejar import CookieJar
from io import BytesIO
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, Request, build_opener, urlopen
from uuid import uuid4

from PIL import Image


def make_photo():
    content = BytesIO()
    Image.new("RGB", (24, 24), "#197657").save(content, "PNG")
    return content.getvalue()


def multipart(values, photo):
    boundary = uuid4().hex
    segments = [
        f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
        for name, value in values.items()
    ]
    segments.extend([
        f'--{boundary}\r\nContent-Disposition: form-data; name="photo"; filename="demo.png"\r\n'
        'Content-Type: image/png\r\n\r\n'.encode(),
        photo,
        f'\r\n--{boundary}--\r\n'.encode(),
    ])
    return b"".join(segments), f"multipart/form-data; boundary={boundary}"


def run(origin, password):
    def api(path, data=None, token=None, photo=None):
        headers = {"Accept": "application/json"}
        if token:
            headers["Authorization"] = "Token " + token
        body = None
        if photo is not None:
            body, headers["Content-Type"] = multipart(data, photo)
        elif data is not None:
            body = json.dumps(data).encode()
            headers["Content-Type"] = "application/json"
        with urlopen(Request(origin + "/api/" + path, data=body, headers=headers), timeout=20) as result:
            content = result.read()
            return json.loads(content) if content else None

    def login(username):
        return api("auth/login/", {"username": username, "password": password})

    admin = build_opener(HTTPCookieProcessor(CookieJar()))

    def page(path, data=None, referer=None):
        payload = urlencode(data).encode() if data is not None else None
        headers = {"Referer": origin + referer} if referer else {}
        with admin.open(Request(origin + path, data=payload, headers=headers), timeout=20) as result:
            return result.read().decode()

    def csrf(html):
        match = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', html)
        if not match:
            raise RuntimeError("The web form did not return a CSRF token.")
        return match.group(1)

    student = login("demo_student")["token"]
    technician = login("demo_technician")
    tech_token = technician["token"]
    try:
        room = api("rooms/?search=101", token=student)["results"][0]
        category = api("categories/?search=Plumbing", token=student)["results"][0]
        submission = api("requests/", {
            "room": room["id"], "category": category["id"],
            "description": "Fictional demonstration: the classroom sink is leaking.",
        }, student, make_photo())
        pk = submission["id"]
        detail = f"/requests/{pk}/"
        api_path = f"requests/{pk}/"

        page("/login/", {
            "username": "demo_manager", "password": password,
            "csrfmiddlewaretoken": csrf(page("/login/")), "next": detail,
        }, "/login/")
        for action, fields in [
            ("review", {}), ("priority", {"priority": "high"}),
            ("assign", {"technician": technician["user"]["id"]}),
        ]:
            page(detail, {"csrfmiddlewaretoken": csrf(page(detail)), "action": action, **fields}, detail)

        assigned = api(api_path, token=tech_token)
        if assigned["status"] != "assigned":
            raise RuntimeError("The technician did not receive the assignment.")
        api(api_path + "actions/", {"action": "start"}, tech_token)
        api(api_path + "actions/", {"action": "progress", "remarks": "Replaced the gasket."}, tech_token)
        api(api_path + "actions/", {
            "action": "complete", "remarks": "Tested the sink. The leak is fixed.",
        }, tech_token, make_photo())

        resolved = api(api_path, token=student)
        if resolved["status"] != "completed" or len(resolved["attachments"]) != 2:
            raise RuntimeError("Completion details or evidence are missing.")
        closed = api(api_path + "actions/", {"action": "close"}, student)
        if closed["status"] != "closed" or "acknowledged" not in page(detail).lower():
            raise RuntimeError("The closed request is missing its audit event.")
        print(f"{closed['number']} closed through the live API and web desk.")
    finally:
        api("auth/logout/", {}, student)
        api("auth/logout/", {}, tech_token)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", default="http://127.0.0.1:8000")
    parser.add_argument("--seed-password", help="Provide only a fictional development password.")
    args = parser.parse_args()
    run(args.origin.rstrip("/"), args.seed_password or getpass.getpass("Demo account password: "))
