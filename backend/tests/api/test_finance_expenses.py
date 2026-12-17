from __future__ import annotations

import uuid
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.database import expenses
from tests.conftest import TEST_USER_ID

TRIP = uuid.uuid4()


@pytest.fixture(autouse=True)
def finance_owner(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "finance_owner_user_id", TEST_USER_ID)


def record(monkeypatch: pytest.MonkeyPatch, name: str, result: object = None) -> list:
    calls: list = []

    def fake(*args, **kwargs):
        calls.append((args, kwargs))
        return result

    monkeypatch.setattr(expenses, name, fake)
    return calls


def test_expense_routes_are_owner_only(
    authed_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "finance_owner_user_id", uuid.uuid4())
    for name in (
        "list_month", "correct", "list_labels", "create_label",
        "list_trips", "trip_expenses", "create_trip", "update_trip", "delete_trip",
    ):
        record(monkeypatch, name)

    responses = [
        authed_client.get("/finance/expenses", params={"month": "2026-12", "tab": "personal"}),
        authed_client.patch("/finance/expenses", json={"ids": [str(uuid.uuid4())]}),
        authed_client.get("/finance/labels"),
        authed_client.post("/finance/labels", json={"name": "bakery"}),
        authed_client.get("/finance/trips"),
        authed_client.get(f"/finance/trips/{TRIP}/expenses"),
        authed_client.post(
            "/finance/trips",
            json={"name": "Lisbon", "startDate": "2026-08-03", "endDate": "2026-08-10"},
        ),
        authed_client.patch(f"/finance/trips/{TRIP}", json={"name": "Porto"}),
        authed_client.delete(f"/finance/trips/{TRIP}"),
    ]

    assert [r.status_code for r in responses] == [403] * 9


def test_get_expenses_passes_month_and_tab(
    authed_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = record(monkeypatch, "list_month", {"rows": []})

    response = authed_client.get(
        "/finance/expenses", params={"month": "2026-08", "tab": "work", "needs_review": "true"}
    )

    assert response.status_code == 200
    assert calls == [((TEST_USER_ID, date(2026, 8, 1), "work", True), {})]


@pytest.mark.parametrize("params", [{"month": "2026-13"}, {"month": "Aug"}, {"tab": "fun"}])
def test_get_expenses_rejects_bad_month_or_tab(
    authed_client: TestClient, monkeypatch: pytest.MonkeyPatch, params: dict
) -> None:
    record(monkeypatch, "list_month")

    response = authed_client.get("/finance/expenses", params={"month": "2026-08", **params})

    assert response.status_code == 422


def test_patch_sets_owner_category(
    authed_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    ids = [uuid.uuid4() for _ in range(3)]
    label = uuid.uuid4()
    calls = record(monkeypatch, "correct", [])

    response = authed_client.patch(
        "/finance/expenses",
        json={"ids": [str(i) for i in ids], "category": "regular", "addLabels": [str(label)]},
    )

    assert response.status_code == 200
    assert calls == [
        (
            (TEST_USER_ID, ids),
            {"category": "regular", "add_labels": [label], "remove_labels": []},
        )
    ]


def test_patch_rejects_unknown_category(
    authed_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    record(monkeypatch, "correct", [])

    response = authed_client.patch(
        "/finance/expenses", json={"ids": [str(uuid.uuid4())], "category": "groceries"}
    )

    assert response.status_code == 422


def test_create_label_trims_the_name(
    authed_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = record(monkeypatch, "create_label", {"id": "x", "name": "bakery"})

    response = authed_client.post("/finance/labels", json={"name": "  bakery "})

    assert response.status_code == 200
    assert calls == [((TEST_USER_ID, "bakery"), {})]
    assert authed_client.post("/finance/labels", json={"name": "  "}).status_code == 422


def test_create_trip_passes_fields(
    authed_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = record(monkeypatch, "create_trip", {"id": "t"})

    response = authed_client.post(
        "/finance/trips",
        json={"name": "Lisbon", "startDate": "2026-08-03", "endDate": "2026-08-10"},
    )

    assert response.status_code == 200
    assert calls == [
        (
            (TEST_USER_ID, {
                "name": "Lisbon",
                "start_date": date(2026, 8, 3),
                "end_date": date(2026, 8, 10),
                "budget": None,
            }),
            {},
        )
    ]


def test_trip_cannot_end_before_it_starts(
    authed_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    record(monkeypatch, "create_trip")

    response = authed_client.post(
        "/finance/trips",
        json={"name": "Lisbon", "startDate": "2026-08-10", "endDate": "2026-08-03"},
    )

    assert response.status_code == 422


def test_update_trip_sends_only_changed_fields(
    authed_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = record(monkeypatch, "update_trip", {"id": str(TRIP)})

    response = authed_client.patch(f"/finance/trips/{TRIP}", json={"endDate": "2026-08-12"})

    assert response.status_code == 200
    assert calls == [((TEST_USER_ID, TRIP, {"end_date": date(2026, 8, 12)}), {})]


def test_update_trip_refuses_clearing_a_date(
    authed_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    record(monkeypatch, "update_trip")

    response = authed_client.patch(f"/finance/trips/{TRIP}", json={"endDate": None})

    assert response.status_code == 422


def test_delete_trip(authed_client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = record(monkeypatch, "delete_trip")

    assert authed_client.delete(f"/finance/trips/{TRIP}").status_code == 204
    assert calls == [((TEST_USER_ID, TRIP), {})]


def test_trip_expenses_passes_trip(
    authed_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = record(monkeypatch, "trip_expenses", [])

    assert authed_client.get(f"/finance/trips/{TRIP}/expenses").status_code == 200
    assert calls == [((TEST_USER_ID, TRIP), {})]
