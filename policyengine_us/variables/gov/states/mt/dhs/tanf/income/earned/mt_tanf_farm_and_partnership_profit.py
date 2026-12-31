from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    PARENT_AGE_GAP,
    income_is_in_case,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def _receives_ssi(person, year):
    """Whether a person gets SSI in any month, entered or calculated."""
    receives = add(person, year, ["receives_ssi"]) > 0
    takes_up = person("takes_up_ssi_if_eligible", year)
    for month in year.get_subperiods(MONTH):
        # An entered payment leaves zero for everybody else (Core #810).
        calculated = takes_up & (person("ssi_if_takes_up", month) > 0)
        own = reported(person, "ssi", month)
        receives = receives | where(own, person("ssi", month) > 0, calculated)
    return receives


def is_clear_member(person, year):
    """Whether the entries show that a person is in the home's cash aid case."""
    # ARM 37.78.208 includes the child and minors of the second degree of
    # kinship, their parents and stepparents, but no unrelated child.
    # A student of 19 is outside the case under ARM 37.78.103(35).
    age = person("age", year)
    head = person("is_tax_unit_head", year)
    spouse = person("is_tax_unit_spouse", year)
    # The model may classify a grown child on the return as a spouse.
    home = person.spm_unit
    head_age = home.max(where(head, age, 0))
    maybe_grown_child = spouse & (age <= head_age - PARENT_AGE_GAP)
    related_child = (age < 18) & person("is_related_to_head_or_spouse", year)
    member = (related_child | head | spouse) & ~_receives_ssi(person, year)
    return income_is_in_case(person, year) & member & ~home.any(maybe_grown_child)


class mt_tanf_farm_and_partnership_profit(Variable):
    value_type = float
    entity = Person
    label = "Montana TANF profit from a farm and from working in a partnership"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Montana counts farm profit and active partnership profit as earnings, "
        "treating each loss as zero. Only related minors, the tax head and the "
        "spouse contribute this income, and only in a home with one return "
        "where nobody else could be a child's parent. A spouse at least 12 "
        "years younger than the head could be a grown child, so the whole "
        "home's profit stays out."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.103",
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.208",
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.402",
    )
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        farm = max_(person("farm_operations_income", period), 0)
        share = person("partnership_income", period)
        passive = max_(person("passive_partnership_s_corp_income", period), 0)
        # Schedule K-1, box 14, for a partner whose share isn't entered.
        from_work = max_(person("partnership_self_employment_net_earnings", period), 0)
        profit = farm + where(share == 0, from_work, max_(share - passive, 0))
        if not np.any(profit > 0):
            return profit
        return where(is_clear_member(person, period), profit, 0)
