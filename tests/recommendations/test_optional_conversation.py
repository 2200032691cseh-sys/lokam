import pytest
from django.urls import NoReverseMatch, reverse


def test_lok_058_conversation_has_no_public_entry_point():
    with pytest.raises(NoReverseMatch):
        reverse("profiles:conversation", args=["synthetic-member"])
