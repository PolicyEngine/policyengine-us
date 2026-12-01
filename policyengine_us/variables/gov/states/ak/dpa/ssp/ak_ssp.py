from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._ssi_living_arrangement_amount import (
    ssi_living_arrangement_amount,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)


class ak_ssp(Variable):
    value_type = float
    entity = Person
    label = "Alaska Adult Public Assistance"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.AK
    exhaustive_parameter_dependencies = ["gov.states.ak.dpa.ssp", "gov.ssa.ssi"]
    reference = (
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ak.pdf#page=1",
        "https://www.akleg.gov/basis/statutes.asp#47.25.430",
        "https://www.akleg.gov/statutesPDF/aac%20Title%207.pdf#page=829",
    )

    def formula(person, period, parameters):
        payment_standard = person("ak_ssp_payment_standard", period)
        claim_type = person("ak_ssp_claim_type", period)
        claim_type_values = claim_type.possible_values
        # The one-eligible-couple standard includes an individual SSI rate.
        individual_rate = ssi_living_arrangement_amount(
            person, period, parameters, parameters(period).gov.ssa.ssi.amount.individual
        )
        federal_part = where(
            claim_type == claim_type_values.COUPLE_ONE_ELIGIBLE,
            individual_rate,
            person("ssi_amount_if_eligible", period),
        )
        income = person("ak_ssp_countable_income", period)
        state_supplement = min_(
            payment_standard, max_(0, payment_standard + federal_part - income)
        ) * person("ak_ssp_eligible", period)
        couple_supplement = _ssi_couple_total(
            person, period.this_year, state_supplement
        )
        return where(
            claim_type == claim_type_values.COUPLE_BOTH_ELIGIBLE,
            couple_supplement / 2,
            state_supplement,
        )
