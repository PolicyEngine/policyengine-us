from functools import reduce

from policyengine_core.model_api import *
from policyengine_core import periods

# The earliest year the model computes. CountryTaxBenefitSystem backdates every
# parameter to the start of this year and no further, so a parameter first
# dated later has no value for an earlier period. A formula that reads an
# earlier period (for example, income from a prior year) must not reach before
# this year.
FIRST_MODELED_YEAR = 2015

# The first year checked by default when deciding whether a structural reform
# applies: the base year of the default dataset. It stays fixed when
# CURRENT_YEAR moves, so a reform that is on only in an earlier year still
# applies.
EARLIEST_STRUCTURAL_REFORM_YEAR = 2024
# How many years a reform factory checks, counting the first.
STRUCTURAL_REFORM_CHECK_YEARS = 10


def reform_is_active(parameters, period, path: str, condition=bool) -> bool:
    """Whether a structural reform is switched on in any year a factory checks.

    A reform factory installs its reform for the whole simulation when the
    reform is on in any of the ``STRUCTURAL_REFORM_CHECK_YEARS`` years that
    start at ``period``. A reform switched on only from a later year therefore
    still applies in that year.

    ``path`` is the dotted path, from the root ``parameters`` node, of the
    parameter or parameter node that switches the reform on, such as
    ``"gov.contrib.tax_exempt.in_effect"``. ``condition`` receives that
    parameter's value, or the node, in each year and says whether the reform
    is on. It defaults to ``bool``, which suits an ``in_effect`` toggle; pass
    one for a reform switched on another way, such as a rate above zero.
    """
    node = reduce(getattr, path.split("."), parameters)
    current_period = periods.period(period)
    for _ in range(STRUCTURAL_REFORM_CHECK_YEARS):
        if condition(node(current_period)):
            return True
        current_period = current_period.offset(1, "year")
    return False


def str_to_instant(s):
    return periods.Instant(tuple(map(lambda s: int(s), s.split("-"))))


def add_to_list_parameter(parameter, names) -> None:
    """Add variable names to every dated value of a list parameter.

    A reform that pays a new benefit or credit calls this in its
    ``modify_parameters`` to add its variable to an aggregate's list, such as
    ``gov.household.spm_unit_benefits``. Every baseline member stays in the
    list in every period, so the reform does not redefine the aggregate, and a
    program the baseline list gains later reaches the reform too.

    The names follow the existing members, in the order given. A name already
    in the list for a period is not added again for that period, so a reform
    applied twice, or two reforms that add the same variable, count it once.
    Each dated value keeps its metadata.

    Every call marks the parameter, and each node above it, modified, even a
    call that adds nothing. Core's macro cache reads the flag as "differs from
    current law". ``CountryTaxBenefitSystem`` clears every flag below the root
    before it applies a reform it is given for the second time, and that
    second call finds each name present.
    """
    names = list(dict.fromkeys(names))
    _change_list_parameter(
        parameter,
        lambda members: members + [name for name in names if name not in members],
    )


def remove_from_list_parameter(parameter, names) -> None:
    """Take variable names out of every dated value of a list parameter.

    A reform that ends a benefit or credit calls this in its
    ``modify_parameters``, and ``add_to_list_parameter`` for what replaces it.
    Every other member stays, in order. Names the list lacks are ignored, so a
    reform can be applied twice. The parameter is marked modified as in
    ``add_to_list_parameter``.
    """
    names = set(names)
    _change_list_parameter(
        parameter, lambda members: [name for name in members if name not in names]
    )


def _change_list_parameter(parameter, change) -> None:
    """Replace each dated list of members with ``change(members)``."""
    # values_list runs newest first. Each value lasts until the day before the
    # next newer value starts; the newest has no end.
    newer_start = None
    for index, value_at_instant in enumerate(list(parameter.values_list)):
        members = value_at_instant.value
        if members is not None:
            changed = change(list(members))
            if changed != members:
                parameter.update(
                    start=value_at_instant.instant_str,
                    stop=(
                        None
                        if newer_start is None
                        else str_to_instant(newer_start).offset(-1, "day")
                    ),
                    value=changed,
                )
                # Parameter.update replaces this dated entry and clears its metadata.
                parameter.values_list[index].metadata = value_at_instant.metadata.copy()
        newer_start = value_at_instant.instant_str
    parameter.mark_as_modified()


def backdate_parameters(root: str = None, first_instant: str = "2021-01-01") -> Reform:
    first_instant = str_to_instant(first_instant)
    node = root
    for param in node.get_descendants():
        if hasattr(param, "values_list"):
            earliest = param.values_list[-1]
            earliest_value = earliest.value
            earliest_instant = str_to_instant(earliest.instant_str)
            if first_instant < earliest_instant:
                num_days = (earliest_instant.date - first_instant.date).days
                param.update(
                    period=periods.Period(("day", first_instant, num_days)),
                    value=earliest_value,
                )
    return root
