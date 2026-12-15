"""BDD: emails that arrive during the watcher's search, fetch or renewal (G4I-1)."""
from pytest_bdd import scenarios, when

scenarios("efterfix_idle_kapplopning.feature")


def _deliver_during(env, command):
    def second():
        env.fake.deliver("INBOX", subject="Under " + command)

    env.fake.during(command, second)
    env.fake.deliver("INBOX", subject="Först")


@when("an email arrives in INBOX and another arrives while the watcher fetches the first")
def during_fetch(env):
    _deliver_during(env, "UID FETCH")


@when("an email arrives in INBOX and another arrives while the watcher searches for the first")
def during_search(env):
    _deliver_during(env, "UID SEARCH")


@when("an email arrives in INBOX just as IDLE is renewed")
def at_renewal(env):
    env.fake.during("DONE", lambda: env.fake.deliver("INBOX", subject="Vid förnyelsen"))
