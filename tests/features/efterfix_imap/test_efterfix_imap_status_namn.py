"""BDD: the count in the STATUS response is parsed only from the parentheses, not from the mailbox name (K1/F1)."""
from pytest_bdd import scenarios

scenarios("efterfix_imap_status_namn.feature")
