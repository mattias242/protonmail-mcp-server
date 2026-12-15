"""BDD: mailbox names with %, * and .. must be usable, but not control characters."""
from pytest_bdd import scenarios

scenarios("fix_mappnamn_tecken.feature")
