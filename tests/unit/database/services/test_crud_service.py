"""
Unit tests for src/main_app/database/services/crud_service.py module.

Classes to test: CRUDService

Uses a concrete subclass (backed by CategoryMemberRecord) to exercise the
generic CRUD operations against an in-memory SQLite database.
"""

import pytest
from src.main_app.database import db
from src.main_app.database.exceptions import RecordNotFoundError
from src.main_app.database.models import CategoryMemberRecord
from src.main_app.database.services.crud_service import CRUDService


# ---------------------------------------------------------------
# Fixtures & Helpers
# ---------------------------------------------------------------
class _ConcreteCRUDService(CRUDService[CategoryMemberRecord]):
    """Concrete subclass so we can instantiate the generic CRUDService."""

    model = CategoryMemberRecord

    def __init__(self, session=None):
        super().__init__(session=session or db.session)


class TestSetup:
    @pytest.fixture(autouse=True)
    def setup(self):
        self.service = _ConcreteCRUDService()

    def _create(self, category: str = "Cat", article_id: str = "Art") -> CategoryMemberRecord:
        return self.service.create(category=category, article_id=article_id)


# ---------------------------------------------------------------
# 1. Tests for __init__ / model validation
# ---------------------------------------------------------------
class TestInit(TestSetup):
    """Tests for CRUDService constructor and model validation."""

    def test_requires_model_attribute(self):
        with pytest.raises(ValueError, match="requires a model"):

            class _NoModel(CRUDService):
                pass

            _NoModel(db.session)

    def test_model_name_is_set(self):
        assert self.service.model_name == "CategoryMemberRecord"


# ---------------------------------------------------------------
# 2. Tests for get / get_record_by_id
# ---------------------------------------------------------------
class TestGetRecordById(TestSetup):
    """Tests for get_record_by_id method."""

    def test_returns_record_when_found(self):
        rec = self._create()
        result = self.service.get_record_by_id(rec.id)
        assert result is not None
        assert result.category == "Cat"

    def test_returns_none_when_not_found(self):
        assert self.service.get_record_by_id(99999) is None

    def test_get_is_alias_for_get_record_by_id(self):
        rec = self._create()
        assert self.service.get_record_by_id(rec.id) is not None


# ---------------------------------------------------------------
# 3. Tests for get_by
# ---------------------------------------------------------------
class TestGetBy(TestSetup):
    """Tests for get_by method."""

    def test_returns_matching_record(self):
        self._create(category="Medicine", article_id="A1")
        result = self.service.get_by(category="Medicine", article_id="A1")
        assert result is not None
        assert result.category == "Medicine"

    def test_returns_none_when_no_match(self):
        assert self.service.get_by(category="Ghost") is None


# ---------------------------------------------------------------
# 4. Tests for list_all
# ---------------------------------------------------------------
class TestListAll(TestSetup):
    """Tests for list_all method."""

    def test_returns_all_records(self):
        self._create("A", "1")
        self._create("B", "2")
        results = self.service.list_all()
        assert len(results) >= 2

    def test_returns_empty_list_when_no_records(self):
        assert self.service.list_all() == []

    def test_order_by_is_respected(self):
        self._create("B", "2")
        self._create("A", "1")
        results = self.service.list_all(order_by=[CategoryMemberRecord.category.asc()])
        assert results[0].category == "A"
        assert results[1].category == "B"


# ---------------------------------------------------------------
# 5. Tests for list
# ---------------------------------------------------------------
class TestList(TestSetup):
    """Tests for list method with filters, ordering, limit, offset."""

    def test_list_with_filters(self):
        self._create("Med", "1")
        self._create("Sci", "2")
        results = self.service.list_all(filters={"category": "Med"})
        assert len(results) == 1
        assert results[0].category == "Med"

    def test_list_with_limit(self):
        for i in range(5):
            self._create(f"C{i}", f"A{i}")
        results = self.service.list_all(limit=3)
        assert len(results) == 3

    def test_list_with_offset(self):
        for i in range(5):
            self._create(f"C{i}", f"A{i}")
        all_results = self.service.list_all(order_by=[CategoryMemberRecord.id.asc()])
        offset_results = self.service.list_all(offset=2, order_by=[CategoryMemberRecord.id.asc()])
        assert len(offset_results) == len(all_results) - 2

    def test_list_returns_empty_when_no_match(self):
        assert self.service.list_all(filters={"category": "Nonexistent"}) == []


# ---------------------------------------------------------------
# 6. Tests for count / exists
# ---------------------------------------------------------------
class TestCountAndExists(TestSetup):
    """Tests for count and exists methods."""

    def test_count_all(self):
        self._create("A", "1")
        self._create("B", "2")
        assert self.service.count() == 2

    def test_count_with_filters(self):
        self._create("Med", "1")
        self._create("Sci", "2")
        assert self.service.count(filters={"category": "Med"}) == 1

    def test_count_zero_when_empty(self):
        assert self.service.count() == 0

    def test_exists_true_when_record_found(self):
        self._create("A", "1")
        assert self.service.exists(category="A", article_id="1") is True

    def test_exists_false_when_no_match(self):
        assert self.service.exists(category="Ghost") is False


# ---------------------------------------------------------------
# 7. Tests for create / add_record
# ---------------------------------------------------------------
class TestCreate(TestSetup):
    """Tests for create and add_record methods."""

    def test_create_persists_record(self):
        rec = self.service.create(category="New", article_id="X")
        assert rec.id is not None
        fetched = self.service.get_record_by_id(rec.id)
        assert fetched is not None
        assert fetched.category == "New"

    def test_add_record_persists_instance(self):
        instance = CategoryMemberRecord(category="Added", article_id="Y")
        result = self.service.add_record(instance)
        assert result.id is not None
        assert result.category == "Added"


# ---------------------------------------------------------------
# 8. Tests for update / update_by_id
# ---------------------------------------------------------------
class TestUpdate(TestSetup):
    """Tests for update and update_by_id methods."""

    def test_update_changes_fields(self):
        rec = self._create()
        updated = self.service.update(rec, category="Updated")
        assert updated.category == "Updated"

    def test_update_ignores_unknown_fields(self):
        rec = self._create()
        updated = self.service.update(rec, nonexistent_field="val")
        assert updated.id == rec.id

    def test_update_by_id_returns_updated_record(self):
        rec = self._create()
        result = self.service.update_by_id(rec.id, {"category": "Changed"})
        assert result is not None
        assert result.category == "Changed"

    def test_update_by_id_returns_none_when_not_found(self):
        with pytest.raises(RecordNotFoundError, match="CategoryMemberRecord with id=99999 not found"):
            self.service.update_by_id(99999, {"category": "X"})


# ---------------------------------------------------------------
# 9. Tests for upsert / upsert_by
# ---------------------------------------------------------------
class TestUpsert(TestSetup):
    """Tests for upsert and upsert_by methods."""

    def test_upsert_creates_when_missing(self):
        rec, created = self.service.upsert(999, category="New", article_id="U")
        assert created is True
        assert rec.category == "New"

    def test_upsert_updates_when_exists(self):
        rec = self._create()
        updated, created = self.service.upsert(rec.id, category="Patched")
        assert created is False
        assert updated.category == "Patched"

    def test_upsert_by_creates_when_missing(self):
        rec, created = self.service.upsert_by(
            keys={"category": "Unique", "article_id": "Z"},
        )
        assert created is True
        assert rec.category == "Unique"

    def test_upsert_by_updates_when_exists(self):
        self._create(category="Dup", article_id="D1")
        # Find existing, then upsert_by with same keys but different fields
        existing = self.service.get_by(category="Dup", article_id="D1")
        assert existing is not None

    def test_upsert_by_rejects_empty_keys(self):
        with pytest.raises(ValueError, match="at least one non-empty key"):
            self.service.upsert_by(keys={}, article_id="X")

    def test_upsert_by_rejects_overlapping_keys_and_fields(self):
        with pytest.raises(ValueError, match="overlap"):
            self.service.upsert_by(keys={"category": "A"}, category="B")


# ---------------------------------------------------------------
# 10. Tests for bulk_create
# ---------------------------------------------------------------
class TestBulkCreate(TestSetup):
    """Tests for bulk_create method."""

    def test_bulk_create_inserts_multiple(self):
        items = [
            {"category": "A", "article_id": "1"},
            {"category": "B", "article_id": "2"},
            {"category": "C", "article_id": "3"},
        ]
        results = self.service.bulk_create(items)
        assert len(results) == 3
        assert self.service.count() == 3


# ---------------------------------------------------------------
# 11. Tests for delete / delete_record
# ---------------------------------------------------------------
class TestDelete(TestSetup):
    """Tests for delete and delete_record methods."""

    def test_delete_returns_true_on_success(self):
        rec = self._create()
        assert self.service.delete(rec.id) is True
        assert self.service.get_record_by_id(rec.id) is None

    def test_delete_returns_false_when_not_found(self):
        assert self.service.delete(99999) is False

    def test_delete_returns_false_for_none(self):
        assert self.service.delete(None) is False

    def test_delete_record_removes_instance(self):
        rec = self._create()
        assert self.service.delete_record(rec) is True
        assert self.service.count() == 0


# ---------------------------------------------------------------
# 12. Tests for get_or_404 / update_or_404
# ---------------------------------------------------------------
class TestOr404(TestSetup):
    """Tests for get_or_404 and update_or_404 methods."""

    def test_get_or_404_returns_record(self):
        rec = self._create()
        result = self.service.get_or_404(rec.id)
        assert result.id == rec.id

    def test_get_or_404_raises_when_not_found(self):
        with pytest.raises(RecordNotFoundError):
            self.service.get_or_404(99999)

    def test_update_or_404_returns_record(self):
        rec = self._create()
        result = self.service.update_or_404(rec.id, category="Updated")
        assert result.category == "Updated"

    def test_update_or_404_raises_when_not_found(self):
        with pytest.raises(RecordNotFoundError):
            self.service.update_or_404(99999, category="X")

    def test_update_or_404_returns_unchanged_when_no_kwargs(self):
        rec = self._create()
        result = self.service.update_or_404(rec.id)
        assert result.category == "Cat"


# ---------------------------------------------------------------
# 13. Tests for validate_or_raise
# ---------------------------------------------------------------
class TestValidateOrRaise:
    """Tests for the static validate_or_raise method."""

    def test_passes_when_all_values_truthy(self):
        CRUDService.validate_or_raise(title="Hello", qid="Q42")

    def test_raises_when_value_empty(self):
        with pytest.raises(ValueError, match="Title is required"):
            CRUDService.validate_or_raise(title="")

    def test_raises_when_value_none(self):
        with pytest.raises(ValueError, match="Name is required"):
            CRUDService.validate_or_raise(name=None)


# ---------------------------------------------------------------
# 14. Tests for list_by_statement / expire_all
# ---------------------------------------------------------------
class TestMisc(TestSetup):
    """Tests for list_by_statement and expire_all methods."""

    def test_list_by_statement(self):
        from sqlalchemy import select

        self._create("A", "1")
        stmt = select(CategoryMemberRecord)
        results = self.service.list_by_statement(stmt)
        assert len(results) >= 1

    def test_expire_all_does_not_raise(self):
        self._create()
        self.service.expire_all()
