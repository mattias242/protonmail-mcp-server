"""BDD: mailbox names in modified UTF-7 are shown readably and encoded back symmetrically."""
from pytest_bdd import scenarios

scenarios("fix_mappnamn_utf7.feature")
