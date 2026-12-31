from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._ssi_living_arrangement_amount import (
    ssi_living_arrangement_amount,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_eligible_apart_from_means,
)
from policyengine_us.variables.gov.states.pa.dhs.ssp._pa_ssp_own_countable_income import (
    pa_ssp_own_countable_income,
)


class is_pa_ssp_payable_for_medicaid(Variable):
    value_type = bool
    entity = Person
    label = "Pennsylvania SSP is payable in the month for the SSP-only Medicaid group"
    definition_period = MONTH
    defined_for = StateCode.PA
    reference = (
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter299/s299.36.html",
        # POMS SI 01415.058 K.2.b NOTE; SI 01110.003 A.3
        "https://secure.ssa.gov/poms.nsf/lnx/0501415058#k2b",
        "https://secure.ssa.gov/poms.nsf/lnx/0501110003",
    )
    documentation = """
    Whether a Pennsylvania supplement is payable. pa_ssp answers this for
    everyone except spouses who count as individuals because of a care home
    (pa_ssp_spouse_is_individual). Their own income and resources decide.
    pa_ssp and ssi count spouses one by one too after a move into a personal care
    home. Spouses split only by a domiciliary care home are still paid as a couple
    unless ssi_claim_is_joint is set to false.
    """

    def formula(person, period, parameters):
        entered = monthly_input(person, period, "pa_ssp")
        # A float32 residual at the combined standard is not a payment.
        payable = np.round(person("pa_ssp", period), 2) > 0
        individual = person("pa_ssp_spouse_is_individual", period)
        if entered is not None or not np.any(individual):
            return payable

        # 55 Pa. Code 299.36(a)(2)(iv)(A): "Countable income must be less than
        # the combined total of the FBR and the maximum allowable SSP".
        year = period.this_year
        ssi = parameters(period).gov.ssa.ssi
        p = parameters(period).gov.states.pa.dhs.ssp
        arrangement = person("pa_ssp_living_arrangement", period)
        standard = p.amount.individual[arrangement] + ssi_living_arrangement_amount(
            person, period, parameters, ssi.amount.individual
        )
        limit = np.round(np.round(standard, 2) * MONTHS_IN_YEAR, 2)
        income_eligible = (
            pa_ssp_own_countable_income(person, period, parameters) < limit
        )
        resources = np.round(person("ssi_countable_resources", year).astype(float), 2)
        resource_eligible = resources <= ssi.eligibility.resources.limit.individual
        arrangements = arrangement.possible_values
        in_care_home = (arrangement == arrangements.PERSONAL_CARE) | (
            arrangement == arrangements.DOMICILIARY_CARE
        )
        own_payable = (
            income_eligible
            & resource_eligible
            & _ssi_eligible_apart_from_means(person, year)
            & person("takes_up_ssi_if_eligible", year)
            & (~in_care_home | (person("age_in_month", period) >= p.care_age_threshold))
        )
        return where(individual, own_payable, payable)
