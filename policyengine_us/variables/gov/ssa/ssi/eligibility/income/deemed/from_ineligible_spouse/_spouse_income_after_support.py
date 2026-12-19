"""An ineligible spouse's income before child allocations, net of support paid."""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed._income_after_support import (
    income_after_support,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


def ineligible_spouse_income_after_support(person, period):
    """Return the co-resident ineligible spouse's monthly unearned and earned
    income, less the support the spouse pays, for each claimant.

    20 CFR 416.1163(a) determines the ineligible spouse's income "using the
    appropriate exclusions in § 416.1161(a)", before the allocations for
    ineligible children in (b) and the comparison in (d). 416.1161(a)(10)
    excludes "income used to comply with the terms of court-ordered support,
    or support payments enforced under title IV-D of the Act". POMS SI
    01320.145 C.3 deducts the support "first from gross unearned income" and
    uses "any remaining balance to reduce gross earned income".

    The spouse's child support and alimony expenses are treated as such
    payments. A claimant with no ineligible spouse gets zero for both.
    """
    spouse = _ssi_spouse_index(person, period)
    safe_spouse = np.maximum(spouse, 0)
    has_ineligible_spouse = (spouse >= 0) & person("is_ssi_ineligible_spouse", period)[
        safe_spouse
    ]
    unearned_after_support, earned_after_support = income_after_support(
        person,
        period,
        person("ssi_unearned_income", period),
        person("ssi_earned_income", period),
    )
    unearned_after_support = unearned_after_support[safe_spouse]
    earned_after_support = earned_after_support[safe_spouse]
    return (
        where(has_ineligible_spouse, unearned_after_support, 0),
        where(has_ineligible_spouse, earned_after_support, 0),
    )
