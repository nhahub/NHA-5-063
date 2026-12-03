from app.repositories.interfaces import ListingRepository
from app.repositories.memory_stub import InMemoryStubRepository
from tests.repository_contract import run_ordering_and_paging_contract, run_repository_contract


def test_in_memory_stub_satisfies_contract():
    run_repository_contract(InMemoryStubRepository)


def test_stub_never_claims_durability():
    assert InMemoryStubRepository().durable is False


def test_protocol_compatible():
    assert isinstance(InMemoryStubRepository(), ListingRepository)


def test_separate_instances_do_not_share_state():
    a, b = InMemoryStubRepository(), InMemoryStubRepository()
    from tests.repository_contract import _listing
    a.save_listing(_listing("X1"))
    assert b.get_listing("X1") is None


def test_ordering_and_paging_contract():
    run_ordering_and_paging_contract(InMemoryStubRepository)
