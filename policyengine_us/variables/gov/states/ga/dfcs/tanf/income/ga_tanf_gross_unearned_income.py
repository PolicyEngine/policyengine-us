from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income._parents import (
    is_parent_or_spouse,
)
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income._rounding import (
    sum_monthly_sources,
    truncate_monthly_amount,
)


def _parent_payments(person, period):
    payments = sum_monthly_sources(
        person, period, ["disability_benefits", "strike_benefits"]
    )
    return where(is_parent_or_spouse(person, period), max_(payments, 0), 0)


class ga_tanf_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Georgia TANF gross unearned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://rules.sos.ga.gov/gac/290-2-28",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1205/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1530/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1540/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1605/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1610/",
    )
    defined_for = StateCode.GA

    def formula(person, period, parameters):
        sources = parameters(period).gov.states.ga.dfcs.tanf.income.sources.unearned
        rent = truncate_monthly_amount(person("rental_income", period))
        managed = person("ga_tanf_managed_rental_income", period)
        # Preserve the existing treatment of losses and unclassified rent.
        income = sum_monthly_sources(person, period, sources) + where(
            managed > 0, 0, rent
        )
        # DFCS Chart 1530.1 (MT 79) includes third-party disability and strike pay.
        if period.start >= (2025, 2, 1):
            income = income + _parent_payments(person, period)
        return income
