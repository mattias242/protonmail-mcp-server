"""BDD: a trailing line break and Unicode digits in UIDs and mailbox names are rejected (S6)."""
from pytest_bdd import scenarios

scenarios("efterfix_imap_dolda_tecken.feature")
