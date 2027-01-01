from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_age_attainment import (
    ssi_payment_deferred,
)


def _eligible_before_custody(person, period, parameters):
    # Per IDHS Policy Manual PM 11-01-00, a person must either:
    # 1. Receive SSI, OR
    # 2. Be ineligible for SSI due to income (but meet all other SSI requirements)
    #
    # Note: The policy manual only mentions "disabled" for under-65 persons
    # who are SSI-ineligible due to income, but 89 Ill. Admin. Code 113.40(b)
    # explicitly states: "The Department will make the determination of
    # blindness when the client has been denied SSI on the basis of too
    # much income." So blind persons are also covered.
    #
    # This screens for SSI's age, blindness or disability, resource and
    # immigration rules. The separate cash status test also checks whether
    # the person receives SSI or income rules it out.
    ssi_status_eligible = person("is_ssi_eligible", period)

    # PM 11-01-00: waiting for the first payment is not an income denial.
    waiting = ssi_payment_deferred(person, period, parameters)
    if np.any(waiting):
        receives = (person("ssi", period) > 0) | person("receives_ssi", period)
        denied_for_income = person("uncapped_ssi", period) <= 0
        ssi_status_eligible = ssi_status_eligible & (
            ~waiting | receives | denied_for_income
        )

    # IL AABD has additional qualified noncitizen categories beyond SSI
    # (e.g., abuse victims, trafficking victims, military families per
    # 89 Ill. Admin. Code 113.10), so we check IL-specific immigration.
    immigration_status_eligible = person(
        "il_aabd_immigration_status_eligible_person", period
    )

    return ssi_status_eligible & immigration_status_eligible


class il_aabd_non_financial_eligible_person(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Eligible person for Illinois Aid to the Aged, Blind or Disabled (AABD)"
    reference = (
        "https://www.law.cornell.edu/regulations/illinois/title-89/part-113/subpart-B",
        "https://www.dhs.state.il.us/page.aspx?item=15910",
        "https://www.dhs.state.il.us/page.aspx?item=14428",
        "https://www.dhs.state.il.us/page.aspx?item=14727",
        "https://www.ilga.gov/commission/jcar/admincode/089/089001130B00700R.html",
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        return _eligible_before_custody(person, period, parameters)

    def formula_1988_05_13(person, period, parameters):
        eligible = _eligible_before_custody(person, period, parameters) & ~person(
            "il_aabd_incarcerated_full_month", period
        )
        status = person.spm_unit("il_aabd_institutional_status", period)
        code = status.possible_values
        confirmed = person("il_aabd_institutional_resident", period)
        # A public placement alone does not establish duration. For the
        # other cash exclusions a sole member identifies the resident.
        identified = confirmed | (person.spm_unit.nb_persons() == 1)
        excluded = ((status == code.A) & confirmed) | (
            identified
            & (
                (status == code.C)
                | (status == code.G)
                | (status == code.H)
                | (status == code.I)
            )
        )
        return eligible & ~excluded
