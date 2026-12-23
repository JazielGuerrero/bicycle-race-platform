from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from http.cookies import SimpleCookie
import json
from time import monotonic, sleep
from uuid import UUID, uuid4

import httpx
from behave import given, then, when


def client(context):
    http = httpx.Client(
        base_url=context.config.userdata.get("api_base_url", "http://localhost:8000").rstrip("/") + "/api/v1/",
        timeout=10,
    )
    context.add_cleanup(http.close)
    return http


def account(role):
    name = "Jane Doe" if role == "organiser" else "John Doe"
    return {
        "name": name,
        "email": f"{name.lower().replace(' ', '.')}.{uuid4().hex}@example.test",
        "password": " fictional-race-password ",
        "role": role,
    }


def envelope(response, status):
    assert response.status_code == status, f"{response.request.method} {response.request.url}: expected {status}, got {response.status_code}"
    assert response.headers.get("content-type", "").split(";")[0] == "application/json"
    body = response.json()
    assert isinstance(body, dict)
    assert type(body.get("status")) is int and body["status"] == status
    if status >= 400:
        assert set(body) == {"error", "status"}
        assert isinstance(body["error"], str) and body["error"].strip()
        return body["error"]
    assert set(body) == {"data", "status"}
    return body["data"]


def identifier(value):
    assert isinstance(value, str) and str(UUID(value)) == value


def user_summary(data, details):
    assert isinstance(data, dict)
    assert set(data) == {"identifier", "name", "role"}
    identifier(data["identifier"])
    assert data["name"] == details["name"]
    assert data["role"] == details["role"]
    return data


def credentials(details):
    return {field: details[field] for field in ("email", "password")}


def session_cookie(response):
    cookies = SimpleCookie()
    for header in response.headers.get_list("set-cookie"):
        cookies.load(header)
    assert "session" in cookies
    return cookies["session"]


def registered(http, details):
    response = http.post("users", json=details)
    data = user_summary(envelope(response, 201), details)
    assert "session" not in http.cookies
    return data


def assert_session(response, expected, http):
    data = envelope(response, 201)
    assert isinstance(data, dict) and set(data) == {"user"}
    assert data["user"] == expected
    cookie = session_cookie(response)
    assert cookie.value and cookie["httponly"]
    assert cookie["samesite"].lower() == "lax"
    assert cookie["path"] == "/"
    assert cookie["max-age"] == "2592000"
    assert http.cookies.get("session") == cookie.value
    location = response.headers.get("location")
    assert location
    assert response.request.url.join(location) == response.request.url.join("/api/v1/sessions/current")


def assert_current(response, expected):
    data = envelope(response, 200)
    assert isinstance(data, dict) and set(data) == {"user"}
    assert data["user"] == expected
    assert "no-store" in response.headers.get("cache-control", "").lower()


@given('a new fictional "{role}" account')
def new_account(context, role):
    context.visitor = client(context)
    context.details = account(role)


@given('an independently registered "{role}" account')
def existing_account(context, role):
    new_account(context, role)
    context.user = registered(context.visitor, context.details)


@given('an independently signed-in "{role}" account')
def signed_in_account(context, role):
    existing_account(context, role)
    response = context.visitor.post("sessions", json=credentials(context.details))
    assert_session(response, context.user, context.visitor)


@given("an anonymous visitor")
def anonymous(context):
    context.visitor = client(context)


@given("an anonymous visitor with an invalid session cookie")
def invalid_cookie(context):
    anonymous(context)
    context.visitor.cookies.set("session", "invalid-sealed-session", path="/")


@given("an anonymous visitor with an independently provisioned expired session cookie")
def expired_cookie(context):
    anonymous(context)
    cookie = context.config.userdata.get("expired_session_cookie")
    assert cookie, (
        "Expired-session fixture required: provide a genuinely expired, correctly "
        "sealed session for an existing isolated account using -D expired_session_cookie"
    )
    context.visitor.cookies.set("session", cookie, path="/")


@when("the visitor registers with the account details")
def register(context):
    context.response = context.visitor.post("users", json=context.details)


@when('the visitor registers with "{field}" changed to \'{value}\'')
def invalid_registration(context, field, value):
    details = context.details.copy()
    if value == "missing":
        del details[field]
    else:
        details[field] = json.loads(value)
    context.response = context.visitor.post("users", json=details)


@then("the response contains the registered user")
def registration_result(context):
    context.user = user_summary(envelope(context.response, 201), context.details)
    assert not any(header.lower().startswith("session=") for header in context.response.headers.get_list("set-cookie"))


@then("the visitor has no authenticated session")
def no_session(context):
    assert "session" not in context.visitor.cookies
    envelope(context.visitor.get("sessions/current"), 401)


@when("another visitor registers a Team Lead using the same email with different case and whitespace")
def duplicate_registration(context):
    other = client(context)
    details = account("team_lead")
    details["email"] = f" {context.details['email'].upper()} "
    details["password"] = "different-fictional-password"
    context.response = other.post("users", json=details)
    assert "session" not in other.cookies
    envelope(other.get("sessions/current"), 401)


@then("the original account can still sign in with its original role and password")
def original_account(context):
    sign_in(context)
    session_result(context)
    assert_current(context.visitor.get("sessions/current"), context.user)


@when("the visitor signs in with the account credentials")
def sign_in(context):
    context.response = context.visitor.post("sessions", json=credentials(context.details))


@when("the visitor signs in with different email case and whitespace")
def normalized_sign_in(context):
    payload = credentials(context.details)
    payload["email"] = f" {payload['email'].upper()} "
    context.response = context.visitor.post("sessions", json=payload)


@then("the response establishes a session for that user")
def session_result(context):
    assert_session(context.response, context.user, context.visitor)


@when("the visitor reads their current session")
def current_session(context):
    context.response = context.visitor.get("sessions/current")


@then("the response contains the current user")
def current_result(context):
    assert_current(context.response, context.user)


@when("the visitor signs in with an incorrect password")
def wrong_password(context):
    payload = credentials(context.details)
    payload["password"] = "incorrect-race-password"
    context.response = context.visitor.post("sessions", json=payload)
    context.wrong_password_response = context.response


@when("the visitor signs in with an unknown email")
def unknown_email(context):
    payload = credentials(context.details)
    payload["email"] = account(context.details["role"])["email"]
    context.response = context.visitor.post("sessions", json=payload)


@then("both credential errors are identical")
def generic_errors(context):
    assert envelope(context.wrong_password_response, 401) == envelope(context.response, 401)


@then("the API rejects the request with {status:d}")
def rejected(context, status):
    envelope(context.response, status)


@when("the visitor signs out")
def sign_out(context):
    context.response = context.visitor.delete("sessions/current")


@then("the response clears the session cookie with no content")
def cleared_cookie(context):
    assert context.response.status_code == 204
    assert context.response.content == b""
    cookie = session_cookie(context.response)
    assert cookie["path"] == "/"
    if cookie["max-age"]:
        assert int(cookie["max-age"]) <= 0
    else:
        assert cookie["expires"]
        assert parsedate_to_datetime(cookie["expires"]) <= datetime.now(timezone.utc)
    assert "session" not in context.visitor.cookies


PROFILE_NAMES = {
    "organisers": ("Sky Events", "Cedar Events"),
    "teams": ("Blue Heron Cycling", "Cedar Wheel Club"),
    "riders": ("Alex Doe", "Morgan Doe"),
}


@given('an independent signed-in "{role}" with a baseline "{resource}" profile')
def profile_owner(context, role, resource):
    context.owner = client(context)
    details = account(role)
    expected = registered(context.owner, details)
    assert_session(context.owner.post("sessions", json=credentials(details)), expected, context.owner)
    name = PROFILE_NAMES[resource][0]
    created = envelope(context.owner.post(resource, json={"name": name}), 201)
    assert isinstance(created, dict) and set(created) == {"identifier", "name"}
    identifier(created["identifier"])
    assert created["name"] == name
    context.baseline = envelope(context.owner.get(f"me/{resource}"), 200)
    assert context.baseline == [created]


@given('an independent "{actor}" visitor')
def independent_actor(context, actor):
    if actor == "anonymous":
        anonymous(context)
    else:
        signed_in_account(context, actor)


@when('the visitor attempts to create a "{resource}" profile')
def forbidden_create(context, resource):
    context.response = context.visitor.post(resource, json={"name": PROFILE_NAMES[resource][1]})


@then('the authorized owner\'s "{resource}" collection is unchanged')
def unchanged_collection(context, resource):
    assert envelope(context.owner.get(f"me/{resource}"), 200) == context.baseline


@when("the visitor submits ten incorrect passwords within 60 seconds")
def ten_failures(context):
    context.attempts = []
    context.window_started = monotonic()
    for _ in range(10):
        wrong_password(context)
        context.attempts.append(context.response)
    assert monotonic() - context.window_started < 60


@then("each failed attempt returns the same generic 401")
def failed_attempts(context):
    errors = [envelope(response, 401) for response in context.attempts]
    assert len(errors) == 10 and len(set(errors)) == 1


@when("the visitor submits another incorrect password within the same window using a differently normalized email")
def throttled_attempt(context):
    payload = credentials(context.details)
    payload["email"] = f" {payload['email'].upper()} "
    payload["password"] = "incorrect-race-password"
    assert monotonic() - context.window_started < 60
    context.response = context.visitor.post("sessions", json=payload)
    assert monotonic() - context.window_started < 60
    context.last_failure_completed = monotonic()


@when("the visitor signs in with correct credentials after the rolling window has elapsed")
def after_throttle_window(context):
    # Wait from the last response so all ten recorded failures have aged out.
    window_end = context.last_failure_completed + 60
    sleep(max(0, window_end - monotonic()))
    sign_in(context)
