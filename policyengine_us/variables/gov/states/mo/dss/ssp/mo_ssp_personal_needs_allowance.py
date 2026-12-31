from policyengine_us.model_api import *


class mo_ssp_personal_needs_allowance(Variable):
    value_type = float
    entity = Person
    label = "Missouri SSP Personal Needs Allowance"
    unit = USD
    definition_period = MONTH
    defined_for = "mo_snc_eligible"
    reference = (
        "https://revisor.mo.gov/main/OneSection.aspx?section=208.030",
        "https://dssmanuals.mo.gov/supplemental-aid-to-the-blind/0415-000-00/0415-005-00/0415-005-05/",
        "https://dssmanuals.mo.gov/wp-content/uploads/2022/07/mhabd-appendix-j.pdf#page=4",
        "https://dmh.mo.gov/medicaid-eligibility/understanding-types-medicaid/me-codes/explained",
    )

    def formula(person, period, parameters):
        dmh_alternate_care = person("mo_ssp_is_dmh_alternate_care", period)
        other_funds = person("mo_ssp_receives_other_personal_expense_funds", period)
        eligible = ~(dmh_alternate_care | other_funds)
        return (
            eligible
            * parameters(period).gov.states.mo.dss.ssp.snc.personal_needs_allowance
        )
