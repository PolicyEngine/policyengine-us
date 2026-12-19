"""Put everyone in a situation's only household."""


def put_everyone_in_only_household(situation):
    """Add anyone left out of the only household in ``situation`` to it.

    Core gives each person who is in no household one of their own. That one would
    not be in the state of the household the situation gives. A situation for
    people who live apart gives a household for each.
    """
    if not isinstance(situation, dict):
        return situation
    people = situation.get("people")
    households = situation.get("households")
    if (
        not isinstance(people, dict)
        or not isinstance(households, dict)
        or len(households) != 1
    ):
        return situation
    ((name, household),) = households.items()
    if not isinstance(household, dict):
        return situation
    members = household.get("members", [])
    if isinstance(members, str) or (
        isinstance(members, int) and not isinstance(members, bool)
    ):
        members = [members]
    if not isinstance(members, (list, tuple)):
        # Core reports what is wrong.
        return situation
    listed = {str(member) for member in members}
    left_out = [person for person in people if str(person) not in listed]
    if not left_out:
        return situation
    household = {**household, "members": [*members, *left_out]}
    return {**situation, "households": {name: household}}
