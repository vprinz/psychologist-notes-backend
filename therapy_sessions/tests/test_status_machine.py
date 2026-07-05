import pytest

from accounts.models import Therapist
from clients.models import Client
from therapy_sessions.models import InvalidTransition, Session, SessionStatus


@pytest.fixture
def session(db):
    therapist = Therapist.objects.create_user(email="a@example.com", password="x-123")
    client = Client.objects.create(therapist=therapist, display_name="Анна К.")
    return Session.objects.create(therapist=therapist, client=client)


def test_happy_path(session):
    for status in [
        SessionStatus.UPLOADING,
        SessionStatus.TRANSCRIBING,
        SessionStatus.GENERATING,
        SessionStatus.READY,
    ]:
        session.transition_to(status)
    session.refresh_from_db()
    assert session.status == SessionStatus.READY


def test_skipping_state_is_rejected(session):
    with pytest.raises(InvalidTransition):
        session.transition_to(SessionStatus.READY)


def test_failed_reachable_from_any_working_state(session):
    session.transition_to(SessionStatus.UPLOADING)
    session.transition_to(SessionStatus.FAILED)
    session.refresh_from_db()
    assert session.status == SessionStatus.FAILED


def test_terminal_states_are_final(session):
    session.transition_to(SessionStatus.FAILED)
    with pytest.raises(InvalidTransition):
        session.transition_to(SessionStatus.RECORDING)
