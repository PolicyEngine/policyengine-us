from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._ssi_state_supplement import (
    federal_supplement_payment,
)
from policyengine_us.variables.gov.states.mi.mdhhs.ssp._mi_ssp_budget import (
    care_balance,
    has_care_cutoff,
)
from policyengine_us.variables.gov.states.mi.mdhhs.ssp.mi_ssp_living_arrangement import (
    MISSPLivingArrangement,
)


class mi_ssp_person(Variable):
    value_type = float
    entity = Person
    label = "Michigan State Supplementary Payment per person"
    unit = USD
    definition_period = MONTH
    defined_for = "mi_ssp_eligible"
    reference = (
        "https://secure.ssa.gov/poms.nsf/lnx/0501320430",
        "https://secure.ssa.gov/poms.nsf/lnx/0502005030",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/660.pdf#page=1",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/RF/Public/RFT/248.pdf#page=2",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/mi.html",
        "https://secure.ssa.gov/poms.nsf/lnx/0502001010",
        "https://secure.ssa.gov/poms.nsf/lnx/0502001005",
    )

    def formula(person, period, parameters):
        couple_eligible = person("mi_ssp_couple_eligible", period)
        base_amount = where(
            couple_eligible,
            person("mi_ssp_couple_amount", period),
            person("mi_ssp_individual_amount", period),
        )
        # A negative monthly uncapped SSI is the excess countable income
        # remaining after the federal benefit rate. It reduces the supplement.
        uncapped_ssi = person("uncapped_ssi_before_combined_limit", period)
        reduction = max_(0, -uncapped_ssi)
        return max_(0, base_amount - reduction)

    def formula_2016(person, period, parameters):
        payment = mi_ssp_person.formula(person, period, parameters)
        category = person("mi_ssp_payment_category", period)
        care = has_care_cutoff(category)
        # RFT 248 publishes whole cents. Restore those cents before
        # subtracting income, doubling the half-couple rate first.
        individual = np.round(
            person("mi_ssp_individual_amount", period).astype(np.float64), 2
        )
        couple = np.round(
            2 * person("mi_ssp_couple_amount", period).astype(np.float64), 2
        )
        balance = care_balance(person, period, individual, couple)
        payment = where(care, max_(0, balance), payment)
        ssa_administered = care | (category == MISSPLivingArrangement.INSTITUTION)

        # SI 02001.010: preserve mills, dropping fourth and later digits.
        # Allow half a float32 step for the stored income, never for a
        # positive amount that has already been rounded to cents.
        income = person("ssi_countable_income_monthly", period)
        adjusted = payment.astype(np.float64) + np.spacing(income) / 2
        if period.start.year >= 2026:
            # The shared minimum parameter starts in January 2026.
            # A reduced care supplement implies no remaining federal SSI.
            rounded = federal_supplement_payment(adjusted, parameters, period)
        else:
            rounded = np.ceil(np.floor(adjusted * 1_000) / 10) / 100
        return where(ssa_administered & (payment > 0), rounded, payment)
