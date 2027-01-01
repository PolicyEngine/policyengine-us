from policyengine_us.model_api import *


class is_snap_resident_supporting_spouse(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "SNAP assumes a resident supports a spouse at home"
    documentation = (
        "Medicaid allows income made available to a spouse at home up to "
        "the spouse's maintenance needs allowance less their own income. "
        "The minimum allowance of 150 percent of the two-person poverty "
        "guideline generally exceeds the one-person SNAP gross limit. "
        "Without a separate allocation input, SNAP counts the resident's "
        "full income when Medicaid pays and a spouse lives at home. This "
        "can overstate support by including personal needs money. SSI "
        "recipients are excepted because the $30 SSI payment is for the "
        "resident's own needs."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396r-5#d",
        "https://www.law.cornell.edu/cfr/text/7/273.11#d_1",
    )

    def formula(person, period, parameters):
        resident = person("is_snap_institution_resident", period)
        setting = person("medicaid_ltss_setting", period)
        medicaid_pays = (
            person("ssi_medicaid_pays_majority_of_care", period)
            | person("is_in_medicaid_facility", period)
            | (setting == setting.possible_values.INSTITUTIONAL)
        )
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        spouse_at_home = person.marital_unit.any(~resident)
        return resident & medicaid_pays & ~receives_ssi & spouse_at_home
