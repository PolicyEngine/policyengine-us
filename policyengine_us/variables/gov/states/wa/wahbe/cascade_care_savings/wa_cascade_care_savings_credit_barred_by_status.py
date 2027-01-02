from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported


def reported_nonbuyer(person, period, parameters):
    entered = reported(person, "pays_aca_premium", period)
    if not entered.any():
        return entered
    pays = person("pays_aca_premium", period)
    # 45 CFR 147.102(c)(1): a covered child after the three oldest
    # pays no additional premium. Rank within the state coverage group,
    # since status can exclude these children from federal enrollment.
    p = parameters(period).gov.aca
    age = person("age", period)
    child = age <= p.slcsp.max_child_age
    charged = person.tax_unit.sum(child & pays)
    youngest = person.tax_unit.min(where(child & pays, age, np.inf))
    covered = child & (charged >= p.max_child_count) & (age <= youngest)
    return entered & ~pays & ~covered


class wa_cascade_care_savings_credit_barred_by_status(Variable):
    value_type = bool
    entity = Person
    label = "Washington Cascade Care Savings member barred from the federal credit by immigration status"
    definition_period = YEAR
    defined_for = StateCode.WA
    reference = (
        "https://www.wahbexchange.org/content/dam/materials/communications/policy/2026/Final_PY_2027_Cascade_Care_Savings_Policy.pdf#page=6",
        "https://www.wahbexchange.org/content/dam/materials/communications/legislative/2026/PY-2027-CCS-PMPM-MethodologyMemo.pdf#page=6",
    )

    def formula(person, period, parameters):
        status = person("immigration_status", period)
        statuses = status.possible_values
        qualifying_status = (status == statuses.NONIMMIGRANT) | (
            (status == statuses.ASYLUM_APPLICANT)
            & person("meets_aca_pending_asylum_requirements", period)
        )
        coverage = add(person, period, parameters(period).gov.aca.ineligible_coverage)
        # Section 4(3) does not exclude separate filers from state aid.
        return (
            qualifying_status
            & ~reported_nonbuyer(person, period, parameters)
            & ~person("is_aca_ptc_immigration_status_eligible", period)
            & (coverage == 0)
            & ~person("wa_apple_health_expansion_eligible", period)
            & ~person("wa_apple_health_kids_eligible", period)
        )
