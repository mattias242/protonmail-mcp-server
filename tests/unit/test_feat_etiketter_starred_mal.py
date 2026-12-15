"""_check_move: the error for Starred as a target points to flag_email now that the tool exists."""
import pytest

from protonmail_mcp.imap_client import _check_move


@pytest.mark.parametrize("target", ["Starred", "starred"])
def test_starred_target_points_to_flag_email(target):
    with pytest.raises(ValueError, match="flag_email") as exc:
        _check_move("INBOX", target)
    assert "nästa fas" not in str(exc.value)
