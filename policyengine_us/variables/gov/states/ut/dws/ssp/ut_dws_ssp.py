from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status.ssi_federal_living_arrangement import (
    SSIFederalLivingArrangement,
)


class ut_dws_ssp(Variable):
    value_type = float
    entity = Person
    label = "Utah DWS State Supplemental Payment"
    definition_period = MONTH
    unit = USD
    defined_for = "ut_dws_ssp_eligible"
    # The Department of Workforce Services pays this supplement "on a
    # quarterly basis following the end of the quarter" (205-10). The model
    # reports the monthly amount in the month it accrues.
    reference = (
        "https://jobs.utah.gov/infosource/eligibilitymanual/200_Program_Eligibility_Requirements/205-10_State_Supplemental_Payments_to_SSI_Recipients_-_General_Information.htm",
        "https://jobs.utah.gov/infosource/eligibilitymanual/Obsolete_Policy/Obsolete_200/O205/Obsolete_205-10_(01_01_25_to_12_31_25)_State_Supplemental_Payments_to_SSI_Recipients_-_General_Information.htm",
        "https://www.ecfr.gov/current/title-20/section-416.1132#p-416.1132(b)",
        # Statutory basis: Appropriation Act for the Department of Workforce
        # Services.
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ut.html",
    )
    documentation = """
    Couple amounts include only the recipient and their co-resident spouse.
    From January 2025, set ssi_lives_in_another_persons_household and
    ssi_receives_shelter_from_others_in_household for both hosted spouses.
    """

    def formula(person, period, parameters):
        another_household = (
            person("ssi_state_supplement_living_arrangement", period)
            == SSIFederalLivingArrangement.ANOTHER_PERSONS_HOUSEHOLD
        )
        return _ut_dws_ssp_amount(person, period, parameters, another_household)

    def formula_2025_01_01(person, period, parameters):
        # Manual 205-10 pays the hosted couple rate for living in another household.
        another_household = person(
            "ssi_lives_in_another_persons_household", period
        ) & person("ssi_receives_shelter_from_others_in_household", period)
        return _ut_dws_ssp_amount(person, period, parameters, another_household)


def _ut_dws_ssp_amount(person, period, parameters, another_household):
    p = parameters(period).gov.states.ut.dws.ssp.amount
    # The couple amounts apply when both spouses qualify, and each spouse
    # receives half. A person whose spouse does not qualify receives the
    # single person amount.
    eligible = person("ut_dws_ssp_eligible", period)
    couple = _ssi_couple_total(person, period.this_year, eligible.astype(int)) == 2
    # Each spouse's half uses their own living arrangement.
    couple_amount = where(
        another_household, p.couple.another_household, p.couple.own_household
    )
    return where(couple, couple_amount / 2, p.individual)
