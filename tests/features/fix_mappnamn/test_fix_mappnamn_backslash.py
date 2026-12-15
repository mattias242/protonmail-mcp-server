"""BDD: labels with a slash (backslash) in the name must be reachable."""
from pytest_bdd import scenarios

scenarios("fix_mappnamn_backslash.feature")
