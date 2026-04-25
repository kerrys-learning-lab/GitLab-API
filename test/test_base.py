"""Unit tests for the abstract Base class.

These tests verify the contract that Base imposes on its subclasses —
specifically that the abstract properties (filestem, title,
default_table_attributes) must be implemented by any concrete subclass.
"""

import pytest

from gitlab_api.base import Base


class TestBaseAbstract:
    def test_base_is_abstract(self):
        """Base itself cannot be instantiated."""
        with pytest.raises(TypeError):
            Base(gl_data=None)

    def test_subclass_missing_filestem_cannot_instantiate(self):
        """A subclass that omits `filestem` is still abstract and cannot
        be instantiated."""

        class Incomplete(Base):
            @property
            def title(self) -> str:
                return "incomplete"

            @property
            def default_table_attributes(self) -> list[str]:
                return []

        with pytest.raises(TypeError):
            Incomplete(gl_data=None)

    def test_complete_subclass_can_instantiate(self):
        """A subclass that provides all abstract members can be instantiated."""

        class Complete(Base):
            @property
            def filestem(self) -> str:
                return "Complete-1"

            @property
            def title(self) -> str:
                return "complete"

            @property
            def default_table_attributes(self) -> list[str]:
                return []

        obj = Complete(gl_data=None)
        assert obj.filestem == "Complete-1"
