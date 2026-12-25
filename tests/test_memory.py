import json

from test_turn import GOOD, HEADERS, client, fake, post, practising, store  # noqa: F401


def memory_view():
    return client.get("/api/memory", headers=HEADERS).json()


def test_new_person_has_no_opening():
    assert memory_view() == {"opening": "", "practised": [], "habits": []}


def test_habit_is_mentioned_only_after_three_times(fake):  # noqa: F811
    fake["answers"] = [GOOD]
    session = practising(id="a" * 32, other_kind="manager", topic="leave")
    for round_number in range(2):
        post({**session, "round": round_number})
    assert memory_view()["habits"] == []
    assert (
        memory_view()["opening"] == "Last time you practised talking to your manager about leave."
    )
    post({**session, "round": 2})
    assert memory_view()["habits"][0]["seen"] == 3
    assert "watch for one habit" in memory_view()["opening"]


def test_same_round_counts_once(fake, store):  # noqa: F811
    fake["answers"] = [GOOD]
    for _ in range(3):
        post(practising(id="b" * 32))
    assert memory_view()["habits"] == []
    assert len(store.load("local-" + HEADERS["X-Local-User"])["turns"]) == 1


def test_nothing_the_person_said_is_saved(fake, store):  # noqa: F811
    fake["answers"] = [GOOD]
    post(practising(situation="Ravi will cover"))
    saved = store.path.read_text()
    for words in ("Ravi", "sorry to trouble", "Start with the dates"):
        assert words not in saved
    assert json.loads(saved)


def test_delete_removes_everything(fake):  # noqa: F811
    fake["answers"] = [GOOD]
    post(practising())
    assert client.delete("/api/memory", headers=HEADERS).status_code == 204
    assert memory_view()["practised"] == []


def test_people_only_see_their_own_memory(fake):  # noqa: F811
    fake["answers"] = [GOOD]
    post(practising())
    other = {"X-Local-User": "22222222-2222-2222-2222-222222222222"}
    assert client.get("/api/memory", headers=other).json()["practised"] == []


def test_made_up_ids_are_refused_when_deployed(monkeypatch):
    assert client.get("/api/memory").status_code == 401
    monkeypatch.setenv("K_SERVICE", "bettersaid")
    assert client.get("/api/memory", headers=HEADERS).status_code == 503
    monkeypatch.setenv("FIREBASE_PROJECT_ID", "demo")
    main_store = client.get("/api/memory", headers=HEADERS)
    assert main_store.status_code == 401
