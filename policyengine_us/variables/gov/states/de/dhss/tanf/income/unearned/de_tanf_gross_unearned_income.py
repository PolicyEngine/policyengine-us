from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dhss.tanf.eligibility.de_tanf_is_assistance_unit_member import (
    counted_child_support,
    own_total,
    unearned_income_counts,
)


class de_tanf_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Delaware TANF gross unearned income per person"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.DE
    # DSSM 4006(4) and the State Plan's section on computing the benefit
    reference = (
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=10",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/2026/10/TANF-State-Plan-2026-2029.pdf#page=14",
    )

    def formula(person, period, parameters):
        # DSSM 4006(4) leaves out an SSI recipient's income, and the State Plan
        # uses the income "for the assistance unit".
        counts = unearned_income_counts(person, period, parameters)
        # Support that a parent on SSI receives for a child in the unit counts
        # (DSSM 4005.1).
        support = counted_child_support(person, period, counts)
        total = own_total(person, "tanf_gross_unearned_income", period, parameters)
        return where(counts, total, support)
