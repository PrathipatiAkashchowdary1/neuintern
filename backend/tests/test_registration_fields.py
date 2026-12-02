"""The college name and state collected at sign-up."""

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.core.security import hash_password
from app.db.models import EmailOtp, User
from app.schemas.validators import INDIAN_STATES, validate_college_name, validate_state

PASSWORD = "CorrectHorse1!"
BASE = {
    "fullName": "Field Tester",
    "email": "fields@example.com",
    "phone": "9876543210",
    "degree": "B.Tech",
    "branch": "CSE",
    "currentYear": "3rd Year",
    "collegeName": "Osmania University College of Engineering",
    "state": "Telangana",
    "password": PASSWORD,
}


def _verified(db, email="fields@example.com"):
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    db.add(EmailOtp(email=email, otp_hash=hash_password("123456"), purpose="register",
                    expires_at=now + timedelta(minutes=10), verified=True, verified_at=now))
    db.commit()


def register(client, db, **over):
    _verified(db, over.get("email", BASE["email"]))
    return client.post("/api/auth/register", json={**BASE, **over})


# --------------------------------------------------------------------------
# Saved and returned
# --------------------------------------------------------------------------


class TestStored:
    def test_both_fields_are_saved_and_returned(self, client, db):
        r = register(client, db)
        assert r.status_code == 201, r.text
        user = r.json()["data"]["user"]
        assert user["collegeName"] == "Osmania University College of Engineering" and user["state"] == "Telangana"
        db.expire_all()
        row = db.query(User).filter(User.email == "fields@example.com").one()
        assert (row.college_name, row.state) == ("Osmania University College of Engineering", "Telangana")

    def test_me_returns_them(self, client, db):
        register(client, db)
        me = client.get("/api/auth/me").json()["data"]
        assert me["collegeName"].startswith("Osmania") and me["state"] == "Telangana"

    def test_login_returns_them(self, client, db):
        register(client, db)
        client.cookies.clear()
        r = client.post("/api/auth/login", json={"email": "fields@example.com", "password": PASSWORD})
        assert r.json()["data"]["user"]["state"] == "Telangana"

    def test_accounts_created_before_these_fields_existed_still_work(self, client, db, make_user, auth):
        legacy = make_user(email="old@example.com")  # no college or state: like every pre-existing account
        data = client.get("/api/auth/me", headers=auth(legacy)).json()["data"]
        assert data["collegeName"] == "" and data["state"] == ""


# --------------------------------------------------------------------------
# State
# --------------------------------------------------------------------------


class TestState:
    @pytest.mark.parametrize("state", INDIAN_STATES)
    def test_every_state_and_union_territory_is_accepted(self, client, db, state):
        assert register(client, db, state=state).status_code == 201

    def test_there_are_exactly_36_unique_states_and_union_territories(self):
        assert len(INDIAN_STATES) == 36 == len(set(INDIAN_STATES))

    @pytest.mark.parametrize("value", ["Atlantis", "Telangna", "India", "N/A", "123", "Delhi NCR"])
    def test_anything_else_is_rejected(self, client, db, value):
        r = register(client, db, state=value)
        assert r.status_code == 422 and "state or union territory" in r.json()["message"]

    @pytest.mark.parametrize("value", ["", "   "])
    def test_blank_is_rejected(self, client, db, value):
        assert register(client, db, state=value).status_code == 422

    def test_it_is_required(self, client, db):
        _verified(db)
        body = {k: v for k, v in BASE.items() if k != "state"}
        assert client.post("/api/auth/register", json=body).status_code == 422

    @pytest.mark.parametrize("typed,canonical", [("kerala", "Kerala"), ("  TAMIL   NADU ", "Tamil Nadu"), ("west bengal", "West Bengal")])
    def test_spelling_is_normalised_to_the_canonical_form(self, client, db, typed, canonical):
        r = register(client, db, state=typed)
        assert r.status_code == 201 and r.json()["data"]["user"]["state"] == canonical

    def test_validator_function_directly(self):
        assert validate_state("goa") == "Goa"
        with pytest.raises(ValueError):
            validate_state("Mars")


# --------------------------------------------------------------------------
# College name
# --------------------------------------------------------------------------


class TestCollegeName:
    def test_it_is_required(self, client, db):
        _verified(db)
        body = {k: v for k, v in BASE.items() if k != "collegeName"}
        assert client.post("/api/auth/register", json=body).status_code == 422

    @pytest.mark.parametrize("value", ["", "   ", "A"])
    def test_blank_or_one_character_is_rejected(self, client, db, value):
        r = register(client, db, collegeName=value)
        assert r.status_code == 422 and "college name" in r.json()["message"].lower()

    def test_whitespace_is_tidied(self, client, db):
        r = register(client, db, collegeName="  St.   Xavier's    College  ")
        assert r.json()["data"]["user"]["collegeName"] == "St. Xavier's College"

    def test_150_characters_is_the_limit(self, client, db):
        assert register(client, db, collegeName="x" * 150).status_code == 201

    def test_151_characters_is_rejected(self, client, db):
        r = register(client, db, collegeName="x" * 151)
        assert r.status_code == 422 and "150" in r.json()["message"]

    @pytest.mark.parametrize("name", ["Indian Institute of Technology (IIT), Bombay", "NIT Warangal - Telangana", "St. Joseph's Engineering College", "भारतीय प्रौद्योगिकी संस्थान", "A&M College"])
    def test_ordinary_names_with_punctuation_or_other_scripts_are_fine(self, client, db, name):
        assert register(client, db, collegeName=name).status_code == 201

    def test_control_characters_are_rejected(self):
        with pytest.raises(ValueError):
            validate_college_name("Bad\x00Name College")

    def test_is_stored_as_text_not_interpreted(self, client, db):
        nasty = "<script>alert(1)</script> College"
        r = register(client, db, collegeName=nasty)
        assert r.status_code == 201 and r.json()["data"]["user"]["collegeName"] == nasty  # kept verbatim; the UI escapes it


# --------------------------------------------------------------------------
# Admin list
# --------------------------------------------------------------------------


class TestAdminList:
    def test_the_enrollment_list_shows_college_and_state(self, client, db, make_user, make_enrollment, auth):
        register(client, db)
        student = db.query(User).filter(User.email == "fields@example.com").one()
        make_enrollment(student)
        admin = make_user(role="admin")
        rows = client.get("/api/admin/enrollments", headers=auth(admin)).json()["data"]
        mine = next(r for r in rows if r["email"] == "fields@example.com")
        assert mine["collegeName"].startswith("Osmania") and mine["state"] == "Telangana"

    def test_older_students_show_nothing_instead_of_blank_text(self, client, make_user, make_enrollment, auth):
        legacy = make_user(email="old@example.com")
        make_enrollment(legacy)
        rows = client.get("/api/admin/enrollments", headers=auth(make_user(role="admin"))).json()["data"]
        old = next(r for r in rows if r["email"] == "old@example.com")
        assert old["collegeName"] is None and old["state"] is None


# --------------------------------------------------------------------------
# The website's list must match the server's
# --------------------------------------------------------------------------


class TestFrontendParity:
    def test_the_dropdown_offers_exactly_the_states_the_server_accepts(self):
        js = (Path(__file__).resolve().parents[2] / "frontend" / "src" / "data" / "indianStates.js").read_text(encoding="utf-8")
        listed = re.findall(r"'([^']+)'", js)
        assert listed == INDIAN_STATES, "frontend/src/data/indianStates.js and INDIAN_STATES in validators.py have drifted apart"
