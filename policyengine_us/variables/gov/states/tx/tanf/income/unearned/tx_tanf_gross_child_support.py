from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.tanf.income.earned.tx_tanf_gross_earned_income import (
    monthly_income,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


def collects_for_others(person, period):
    """Whether support entered on someone is not for that person: an adult's, or that of
    a child whom an id shows to be a parent."""
    return ~person("tx_tanf_age_eligible_child", period) | (
        linked_child_count(person, period.this_year) > 0
    )


def settled_support_counts(person, period):
    """Whether support entered on someone counts in a home without unsettled income."""
    on_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
    has_child_in_group = person.spm_unit.any(person("tx_tanf_eligible_child", period))
    return ~on_ssi | (collects_for_others(person, period) & has_child_in_group)


class tx_tanf_gross_child_support(Variable):
    value_type = float
    entity = Person
    label = "Texas TANF child support before the deduction"
    documentation = (
        "The child support entered on each person that counts. Current support is the "
        "income of the children it is for, so it does not count if it is entered on a "
        "child who receives SSI. Support entered on an adult counts in full, also if "
        "the adult receives SSI, while a child is in the certified group. If a child on "
        "SSI may be the adult's, that entry does not show whether part of it is for "
        "that child, and the home has tx_tanf_has_unsettled_income. The same goes for "
        "an adult disqualified by immigration status, for whom it may be arrears. Enter "
        "each child's part on that child instead."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        # A-1326.2: ongoing support "is considered as income to the children, even if
        # someone else living in the home receives it".
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1320-types-income",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-403",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-404",
    )
    defined_for = StateCode.TX

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Keep fractions of a cent through the income limit and the grant.
        self.dtype = np.float64

    def formula(person, period, parameters):
        support = monthly_income(person, period, ["child_support_received"])
        unsettled = person.spm_unit("tx_tanf_has_unsettled_income", period)
        return where(settled_support_counts(person, period) | unsettled, support, 0)
