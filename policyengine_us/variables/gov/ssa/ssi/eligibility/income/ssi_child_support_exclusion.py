from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_child import (
    _ssi_child,
)


class ssi_child_support_exclusion(Variable):
    value_type = float
    entity = Person
    label = "SSI child support exclusion"
    documentation = (
        "One-third of the support that an absent parent pays for a child on "
        "SSI. It applies to the child's own countable income, and not to the "
        "income of an ineligible child in a deeming computation, so "
        "ssi_unearned_income still holds the whole amount. The model takes "
        "every child support payment to come from an absent parent."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1382a#b_9",
        "https://www.ecfr.gov/current/title-20/section-416.1124#p-416.1124(c)(11)",
        "https://secure.ssa.gov/poms.nsf/lnx/0500830420",
    )

    def formula(person, period, parameters):
        p_income = parameters(period).gov.ssa.ssi.income
        # A reform that stops counting the support leaves nothing to exclude.
        if "ssi_child_support_income" not in p_income.sources.unearned:
            return 0
        p = p_income.exclusions
        support = max_(person("ssi_child_support_income", period), 0)
        return _ssi_child(person, period, parameters) * support * p.child_support_share
