from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ak.dpa.ssp.ak_ssp_countable_income import (
    _ak_ssp_cash_budgets,
)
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
    reference = (
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ak.pdf#page=1",
        "https://www.akleg.gov/basis/statutes.asp#47.25.430",
        "https://www.akleg.gov/statutesPDF/aac%20Title%207.pdf#page=829",
        "http://dpaweb.hss.state.ak.us/POLICY/PDF/APA-Standards.pdf",
        "http://dpaweb.hss.state.ak.us/manuals/apa/452/452-5_computation_of_benefits.htm",
    )

    def formula(person, period, parameters):
        payment_standard = person("ak_ssp_payment_standard", period)
        claim_type = person("ak_ssp_claim_type", period)
        claim_type_values = claim_type.possible_values
        # The one-eligible-couple standard includes an individual SSI rate.
        individual_rate = ssi_living_arrangement_amount(
            person, period, parameters, parameters(period).gov.ssa.ssi.amount.individual
        )
        # SSI can still use the couple rate for deeming after APA separates
        # the spouses. Keep the individual federal rate in that case.
        deemed_individual = (claim_type == claim_type_values.INDIVIDUAL) & person(
            "is_ssi_spousal_deeming_applies_monthly", period
        )
        federal_part = where(
            (claim_type == claim_type_values.COUPLE_ONE_ELIGIBLE) | deemed_individual,
            individual_rate,
            person("ssi_amount_if_eligible", period),
        )
        income = person("ak_ssp_countable_income", period)
        both = claim_type == claim_type_values.COUPLE_BOTH_ELIGIBLE
        shares = where(both, 2, 1)
        # Round the combined standard once, before dividing a joint claim.
        standard = np.floor((payment_standard + federal_part) * shares + 0.5) / shares
        arrangement = person("ak_ssp_living_arrangement", period)
        assisted = arrangement == arrangement.possible_values.ASSISTED_LIVING
        medical = arrangement == arrangement.possible_values.MEDICAID_FACILITY
        # Separate need standards are documented for 2017 through 2019.
        minimum = 0
        if 2017 <= period.start.year < 2020:
            minimum = parameters(period).gov.states.ak.dpa.ssp.minimum_payment / shares
        # 7 AAC 40.370(f) limits payment to what the applicant would
        # receive with SSI, including the spouse's net contribution.
        cash, cap_income = _ak_ssp_cash_budgets(person, period, parameters)
        payment_income = max_(income, np.floor(cap_income + 0.5))
        supplement = min_(payment_standard, max_(minimum, standard - payment_income))
        # Preserve the existing institutional payment calculation while
        # 7 AAC 40.395 and DPA 452-5 remain unreconciled.
        # For a separated resident, apply that same cap to the individual's
        # cash alone. Federal SSI may still pool or deem the spouse's income.
        federal_spouse_income = person("ssi_couple_computation_applies", period) | (
            person("is_ssi_spousal_deeming_applies_monthly", period)
        )
        uncapped = where(
            medical
            & (claim_type == claim_type_values.INDIVIDUAL)
            & federal_spouse_income,
            individual_rate - cash,
            person("uncapped_ssi", period),
        )
        institutional = max_(0, payment_standard - max_(0, -uncapped))
        state_supplement = where(
            assisted | medical, institutional, supplement
        ) * person("ak_ssp_eligible", period)
        couple_supplement = _ssi_couple_total(
            person, period.this_year, state_supplement
        )
        return where(
            both,
            couple_supplement / 2,
            state_supplement,
        )
