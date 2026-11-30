from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_parent._ssi_parental_deemed_income import (
    ssi_parental_deemed_income,
)


class ok_ssp_unearned_income_deemed_from_ineligible_parent(Variable):
    value_type = float
    entity = Person
    label = "Oklahoma SSP income deemed from ineligible parents"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.OK
    reference = (
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-15-1-6",
        # OKDHS circulation WF 22-15, PDF pages 7 and 14.
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2022-perms/22-15%20Circulation.pdf#page=7",
    )
    documentation = (
        "Monthly SSP parental deeming for applicants younger than 18, with "
        "ineligible-child allocations limited to children younger than 18."
    )

    def formula(person, period, parameters):
        supplied = annual_input(
            person, period, "ssi_unearned_income_deemed_from_ineligible_parent"
        )
        if supplied is not None:
            return supplied / MONTHS_IN_YEAR
        # OAC 340:15-1-6(b)(1) imports the state parental-deeming procedure.
        # The state procedure deems to blind or disabled children under 18.
        allocations = person(
            "ssi_ineligible_child_allocation_monthly", period
        ) * person("ok_ssp_ineligible_child", period)
        return ssi_parental_deemed_income(
            person,
            period,
            parameters,
            allocations,
            deeming_children=person("is_child", period.this_year),
        )
