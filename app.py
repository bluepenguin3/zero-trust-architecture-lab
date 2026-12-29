
import os
import time
ADMIN_SESSION_MAX_AGE = 60
EMPLOYEE_SESSION_MAX_AGE = 120
from functools import wraps
from dotenv import load_dotenv
from flask import Flask, redirect, render_template_string, session, url_for, request
from authlib.integrations.flask_client import OAuth
from database import initialize_database, log_event, get_recent_events
from datetime import datetime
from zoneinfo import ZoneInfo

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ["FLASK_SECRET_KEY"]
initialize_database()

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)

oauth = OAuth(app)

realm = os.environ["KEYCLOAK_REALM"]
server_url = os.environ["KEYCLOAK_SERVER_URL"].rstrip("/")

oauth.register(
    name="keycloak",
    client_id=os.environ["KEYCLOAK_CLIENT_ID"],
    client_secret=os.environ["KEYCLOAK_CLIENT_SECRET"],
    server_metadata_url=(
        f"{server_url}/realms/{realm}/"
        ".well-known/openid-configuration"
    ),
    client_kwargs={
        "scope": "openid profile email",
    },
)


def check_session_policy():
    """Enforce role-based session expiration and audit logging."""
    user = session.get("user") or {}
    roles = session.get("roles", [])
    authenticated_at = session.get("authenticated_at")

    if "admin" in roles:
        max_age = ADMIN_SESSION_MAX_AGE
        role_name = "Administrator"
    elif "employee" in roles:
        max_age = EMPLOYEE_SESSION_MAX_AGE
        role_name = "Employee"
    else:
        max_age = 0
        role_name = "Unknown"

    if (
        not isinstance(authenticated_at, (int, float))
        or time.time() - authenticated_at > max_age
    ):
        username = user.get("preferred_username", "unknown")

        log_event(
            username=username,
            event_type="SESSION_EXPIRED",
            resource=request.path,
            outcome="DENIED",
            details=f"{role_name} session exceeded maximum age",
        )

        session.clear()

        return (
            f"{role_name} session expired. Please sign in again.",
            401,
        )

    return None


def role_required(required_role):
    def decorator(view_function):
        @wraps(view_function)
        def wrapped(*args, **kwargs):
            user = session.get("user")

            if not session.get("user"):
                return redirect(url_for("login"))
            username = user.get("preferred_username", "unknown")
            roles = session.get("roles", [])
            resource = request.path

            # Validate session age before checking resource permissions.
            expiration_response = check_session_policy()
            if expiration_response is not None:
                return expiration_response

            if required_role not in roles:
                log_event(
                    username=username,
                    event_type="ACCESS_DENIED",
                    resource=resource,
                    outcome="DENIED",
                    details=f"Required role: {required_role}",
                )
                return (
                    "Access denied: insufficient permissions.",
                    403,
                )


            log_event(
                username=username,
                event_type="ACCESS_GRANTED",
                resource=resource,
                outcome="GRANTED",
                details=f"Required role: {required_role}",
            )

            return view_function(*args, **kwargs)

        return wrapped
    return decorator

def format_eat(timestamp):
    """Convert UTC audit timestamps to East Africa Time."""
    if not timestamp:
        return "Unknown"

    utc_time = datetime.fromisoformat(
        timestamp.replace("Z", "+00:00")
    )

    eat_time = utc_time.astimezone(
        ZoneInfo("Africa/Nairobi")
    )

    return eat_time.strftime("%Y-%m-%d %H:%M:%S EAT")

@app.route("/")
def home():
    user = session.get("user")
    roles = session.get("roles", [])

    if not user:
        return render_template_string("""
        <!doctype html>
        <html lang="en">
        <head>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1">
            <title>ZTA | Secure Access Portal</title>
            <style>
                * { box-sizing: border-box; }
                body {
                    margin: 0;
                    min-height: 100vh;
                    display: grid;
                    place-items: center;
                    padding: 24px;
                    background: #0b1120;
                    color: #e5e7eb;
                    font-family: Arial, sans-serif;
                }
                main {
                    width: 100%;
                    max-width: 540px;
                    padding: 40px;
                    border: 1px solid #263449;
                    border-radius: 18px;
                    background: #111c2e;
                    text-align: center;
                }
                .brand { color: #60a5fa; font-size: 13px; letter-spacing: 3px; }
                h1 { font-size: 30px; margin: 18px 0 12px; }
                p { color: #9caec4; line-height: 1.7; }
                .button {
                    display: inline-block;
                    margin-top: 18px;
                    padding: 13px 22px;
                    border-radius: 9px;
                    background: #2563eb;
                    color: white;
                    text-decoration: none;
                    font-weight: bold;
                }
                .note { font-size: 12px; margin-top: 28px; }
            </style>
        </head>
        <body>
            <main>
                <div class="brand">ZTA // SECURITY SYSTEM</div>
                <h1>Secure Access Portal</h1>
                <p>
                    Identity-aware access control for your enterprise.
                    Sign in to view your authorized resources.
                </p>
                <a class="button" href="/login">Authenticate with Keycloak</a>
                <p class="note">Identity verification · Role-based access control</p>
            </main>
        </body>
        </html>
        """)


    username = user.get("preferred_username", "Unknown")
    email = user.get("email", "Not provided")
    is_admin = "admin" in roles
    is_employee = "employee" in roles



    expiration_response = check_session_policy()
    if expiration_response is not None:
        return expiration_response


    events = get_recent_events(20) if is_admin else []

    return render_template_string("""
    <!doctype html>
    <html lang="en">
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>ZTA | Security Dashboard</title>
        <style>
            * { box-sizing: border-box; }
            body {
                margin: 0;
                background: #0b1120;
                color: #e5e7eb;
                font-family: Arial, sans-serif;
            }
            header {
                display: flex;
                justify-content: space-between;
                align-items: center;
                gap: 16px;
                flex-wrap: wrap;
                padding: 20px 5%;
                border-bottom: 1px solid #253247;
                background: #101a2b;
            }
            .brand { color: #60a5fa; font-weight: bold; letter-spacing: 2px; }
            .header-right { display: flex; gap: 16px; align-items: center; }
            a { color: #93c5fd; text-decoration: none; }
            a:hover { text-decoration: underline; }
            .logout {
                padding: 9px 13px;
                border: 1px solid #37465e;
                border-radius: 8px;
            }
            main { max-width: 1100px; margin: auto; padding: 36px 22px; }
            .eyebrow { color: #60a5fa; font-size: 12px; letter-spacing: 2px; }
            h1 { margin: 10px 0; font-size: clamp(26px, 4vw, 36px); }
            .muted { color: #9caec4; line-height: 1.6; }
            .grid {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
                gap: 16px;
                margin-top: 28px;
            }
            .card {
                padding: 22px;
                border: 1px solid #263449;
                border-radius: 13px;
                background: #111c2e;
                min-width: 0;
            }
            .card h2 { margin-top: 0; font-size: 16px; }
            .value { font-size: 21px; font-weight: bold; overflow-wrap: anywhere; }
            .status { color: #4ade80; }
            .role {
                display: inline-block;
                margin: 5px 5px 0 0;
                padding: 6px 10px;
                border-radius: 20px;
                background: #1e3a5f;
                color: #bfdbfe;
                font-size: 12px;
            }
            .action {
                display: inline-block;
                margin-top: 12px;
                padding: 10px 14px;
                border-radius: 8px;
                background: #1d4ed8;
                color: white;
            }
            .secondary { background: #263449; }
            footer {
                margin-top: 30px;
                padding-top: 18px;
                border-top: 1px solid #253247;
                color: #73849b;
                font-size: 12px;
            }
        </style>
    </head>
    <body>
        <header>
            <div class="brand">ZTA / SECURITY PORTAL</div>
            <div class="header-right">
                <span class="muted">{{ username }}</span>
                <a class="logout" href="/logout">Sign out</a>
            </div>
        </header>

        <main>
            <div class="eyebrow">SECURE WORKSPACE</div>
            <h1>Welcome, {{ username }}</h1>
            <p class="muted">
                Your identity has been authenticated through Keycloak.
                Available resources depend on your assigned roles.
            </p>

            <div class="grid">
                <section class="card">
                    <h2>Identity status</h2>
                    <div class="value status">Authenticated</div>
                    <p class="muted">Identity provider: Keycloak</p>
                </section>

                <section class="card">
                    <h2>Account</h2>
                    <div class="value">{{ username }}</div>
                    <p class="muted">{{ email }}</p>
                </section>

                <section class="card">
                    <h2>Assigned roles</h2>
                    {% if roles %}
                        {% for role in roles %}
                            {% if role in ["employee", "admin"] %}
                                <span class="role">{{ role }}</span>
                            {% endif %}
                        {% endfor %}
                    {% else %}
                        <p class="muted">No application roles assigned.</p>
                    {% endif %}
                    <p class="muted">Roles determine permitted resources.</p>
                </section>

                {% if is_employee %}
                <section class="card">
                    <h2>Employee resource</h2>
                    <div class="value">Protected access</div>
                    <p class="muted">
                        Open the resource protected by the employee role.
                    </p>
                    <a class="action" href="/protected">Open resource</a>
                </section>
                {% endif %}


                <section class="card">
                    <h2>Access policy</h2>
                    <div class="value">Role-based</div>
                    <p class="muted">
                        The backend checks permissions before serving
                        each protected resource.
                    </p>
                </section>
            </div>


{% if is_admin %}
<section class="card" style="margin-top: 18px;">
    <h2>Security monitoring</h2>
    <p class="muted">
        Recent authentication and access-control events.
        Showing the latest 20 records.
    </p>

    <div style="overflow-x: auto; margin-top: 18px;">
        <table style="width: 100%; border-collapse: collapse;
                      text-align: left; font-size: 13px;">
            <thead>
                <tr style="border-bottom: 1px solid #37465e;
                           color: #93c5fd;">
                    <th style="padding: 12px;">Timestamp (EAT)</th>
                    <th style="padding: 12px;">Username</th>
                    <th style="padding: 12px;">Event</th>
                    <th style="padding: 12px;">Resource</th>
                    <th style="padding: 12px;">Outcome</th>
                    <th style="padding: 12px;">Details</th>
                </tr>
            </thead>

            <tbody>
                {% for event in events %}
                <tr style="border-bottom: 1px solid #263449;">
                    <td style="padding: 12px; white-space: nowrap;">
                        {{ format_eat(event.timestamp) }}
                    </td>
                    <td style="padding: 12px;">
                        {{ event.username }}
                    </td>
                    <td style="padding: 12px;">
                        {{ event.event_type }}
                    </td>
                    <td style="padding: 12px;">
                        {{ event.resource }}
                    </td>
                    <td style="padding: 12px;">
                        {% if event.outcome in ["DENIED", "ALERT"] %}
                            <span style="color: #f87171;">
                                {{ event.outcome }}
                            </span>
                        {% else %}
                            <span style="color: #4ade80;">
                                {{ event.outcome }}
                            </span>
                        {% endif %}
                    </td>
                    <td style="padding: 12px;">
                        {{ event.details or "—" }}
                    </td>
                </tr>
                {% else %}
                <tr>
                    <td colspan="6" class="muted"
                        style="padding: 18px;">
                        No security events recorded yet.
                    </td>
                </tr>
                {% endfor %}
            </tbody>
        </table>
    </div>
</section>
{% endif %}


            <footer>
                ZTA prototype · Access is subject to server-side authorization.
                Dashboard status reflects the current application session.
            </footer>
        </main>
    </body>
    </html>
    """, user=user,
        username=username,
        email=email,
        roles=roles,
        is_admin=is_admin,
        is_employee=is_employee,
        events=events,
        format_eat=format_eat,
    )

@app.route("/login")

def login():
    redirect_uri = url_for("callback", _external=True)

    return oauth.keycloak.authorize_redirect(
        redirect_uri,
        prompt="login"
    )


@app.route("/callback")
def callback():
    token = oauth.keycloak.authorize_access_token()
    user = token.get("userinfo")

    if not user:
        session.clear()
        return "Authentication failed: no verified user information.", 401


    #Read realm roles supplied by Keycloak
    realm_access = user.get("realm_access", {})
    roles = realm_access.get("roles", [])

    session.clear()
    session["user"] = dict(user)
    session["roles"] = roles
    session["authenticated_at"] = time.time()

    log_event(
        username=user.get("preferred_username", "unknown"),
        event_type="LOGIN_SUCCESS",
        resource="/callback",
        outcome="SUCCESS",
        details="Authentication completed through Keycloak",
    )

    return redirect(url_for("home"))


@app.route("/protected")
@role_required("employee")
def protected():
    user = session.get("user")

    return (
    "Employee resource accessed by: "
    + str (user.get("preferred_username", "unknown"))

    )

@app.route("/admin")
@role_required("admin")
def admin():
    return "Welcome to the administrator-only resource."

@app.route("/logout")
def logout():
    user = session.get("user")

    if user:
        log_event(
            username=user.get("preferred_username", "unknown"),
            event_type="LOGOUT",
            resource="/logout",
            outcome="SUCCESS",
            details="Local Flask session ended",
    )


    session.clear()
    return redirect(url_for("home"))


if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False,
    )
