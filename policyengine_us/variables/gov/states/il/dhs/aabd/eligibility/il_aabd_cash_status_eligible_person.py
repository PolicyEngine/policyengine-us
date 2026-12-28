from policyengine_us.model_api import *


class il_aabd_cash_status_eligible_person(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = "il_aabd_non_financial_eligible_person"
    label = "Meets Illinois AABD cash status requirements"
    documentation = (
        "Set takes_up_ssi_if_eligible to false for a person who declines SSI. "
        "A zero SSI amount alone does not indicate refusal. Report sheltered "
        "care with is_in_residential_care_facility. The model preserves cash "
        "eligibility for all reported residents and qualifying noncitizens "
        "because it lacks facility ownership and SSI denial history."
    )
    reference = (
        "https://www.ilga.gov/commission/jcar/admincode/089/089001130A00010R.html",
        "https://www.dhs.state.il.us/page.aspx?item=15910",
        "https://www.dhs.state.il.us/page.aspx?item=15911",
    )

    def formula(person, period, parameters):
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        applies_for_ssi = person("takes_up_ssi_if_eligible", period.this_year)
        # Round to whole cents so floating-point residue cannot count as payable SSI.
        payable = np.round(person("ssi_if_takes_up", period).astype(np.float64), 2) > 0
        status = person("immigration_status", period.this_year)
        noncitizen = status != status.possible_values.CITIZEN
        residential_care = person("is_in_residential_care_facility", period)
        return receives_ssi | applies_for_ssi | ~payable | noncitizen | residential_care
