from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed._need_based_aid import (
    receives_need_based_aid,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_parent._parent_pool import (
    _spouse_filing_elsewhere,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_parent._ssi_parental_deemed_income import (
    ssi_parental_deemed_income,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def all_parents_receive_need_based_aid(person, period):
    """Whether each parent whose income SSI would deem is on need-based aid.

    The parents are those on the child's own return, a parent's spouse on
    another return, and the parents whom the child's ids name in the home.
    If one of them doesn't have the entry, the whole budget stays as it is.
    """
    year = period.this_year
    parent = person("is_ssi_ineligible_parent", year)
    aided = receives_need_based_aid(person, period)
    spouse, elsewhere = _spouse_filing_elsewhere(person, period, parent)
    tax_unit = person.tax_unit

    def any_parent(chosen):
        found = (tax_unit.sum(chosen) + tax_unit.sum(elsewhere & chosen[spouse])) > 0
        for row in co_resident_parent_indices(person, year):
            found = found | ((row >= 0) & chosen[np.maximum(row, 0)])
        return found

    return any_parent(parent & aided) & ~any_parent(parent & ~aided)


class ssi_unearned_income_deemed_from_ineligible_parent_monthly(Variable):
    value_type = float
    entity = Person
    label = "SSI unearned income (deemed from ineligible parent)"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/cfr/text/20/416.1165",
        "https://www.ecfr.gov/current/title-20/section-416.1161#p-416.1161(a)(10)",
        "https://secure.ssa.gov/poms.nsf/lnx/0501320141",
        "https://secure.ssa.gov/poms.nsf/lnx/0501320145",
    )

    def formula(person, period, parameters):
        supplied = annual_input(
            person, period, "ssi_unearned_income_deemed_from_ineligible_parent"
        )
        if supplied is not None:
            return supplied / MONTHS_IN_YEAR
        deemed = ssi_parental_deemed_income(person, period, parameters)
        # 20 CFR 416.1161(a)(2) and POMS SI 01320.141.
        if not np.any(receives_need_based_aid(person, period)):
            return deemed
        return where(all_parents_receive_need_based_aid(person, period), 0, deemed)
