from policyengine_us.model_api import *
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
        uncapped_ssi = person("uncapped_ssi", period)
        reduction = max_(0, -uncapped_ssi)
        return max_(0, base_amount - reduction)

    def formula_2016(person, period, parameters):
        payment = mi_ssp_person.formula(person, period, parameters)
        category = person("mi_ssp_payment_category", period)
        care = has_care_cutoff(category)
        individual = person("mi_ssp_individual_amount", period)
        couple = 2 * person("mi_ssp_couple_amount", period)
        balance = care_balance(person, period, individual, couple)
        payment = where(care, max_(0, balance), payment)
        ssa_administered = care | (category == MISSPLivingArrangement.INSTITUTION)

        federal_amount = person("ssi_amount_if_eligible", period)
        excess_income = max_(0, -person("uncapped_ssi", period))
        # Allow half a float32 step at the income used in the subtraction.
        # Keep the third decimal place before rounding up to cents.
        income_spacing = np.spacing(federal_amount + excess_income)
        mills = np.floor((payment.astype(np.float64) + income_spacing / 2) * 1_000)
        rounded = np.ceil(mills / 10) / 100
        return where(ssa_administered & (payment > 0), rounded, payment)
