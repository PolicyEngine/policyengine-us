from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dhss.tanf.eligibility.de_tanf_is_assistance_unit_member import (
    is_unit_member,
    own_total,
)


class de_tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Delaware TANF gross earned income per person"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.DE
    reference = (
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/2026/10/TANF-State-Plan-2026-2029.pdf#page=9",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/2026/06/Delaware-TANF-State-Plan-2023-2026.pdf#page=6",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/dss/pdf/tanf_ffy2012_stateplan.pdf#page=5",
        # DSSM 4006(4) and the State Plan's section on computing the benefit
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=10",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/2026/10/TANF-State-Plan-2026-2029.pdf#page=14",
    )

    def formula(person, period, parameters):
        # Dependent children's earnings don't count, whether or not they attend
        # school. Neither do the earnings of a person outside the unit: DSSM
        # 4006(4) leaves out an SSI recipient's income, and the State Plan uses
        # the income "for the assistance unit".
        is_child = person("de_tanf_is_dependent_child", period)
        is_member = is_unit_member(person, period, parameters)
        counts = is_member & ~is_child
        total = own_total(person, "tanf_gross_earned_income", period, parameters)
        return where(counts, total, 0)
