from policyengine_us.model_api import *


class ga_tanf_immigration_status_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Georgia TANF citizenship or immigration status requirement"
    definition_period = MONTH
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/tanf/1310/",
        "https://uscode.house.gov/us/usc/t8/s1641/",
    )
    defined_for = StateCode.GA

    def formula(person, period, parameters):
        # Preserve a supplied determination, but do not use the annual
        # formula's January list for later benefit months.
        if has_input_for_period(
            person.simulation, "is_citizen_or_legal_immigrant", period.this_year
        ):
            return person("is_citizen_or_legal_immigrant", period.this_year)
        # Section 1310 recognizes COFA residents from March 9, 2024.
        # Use month end to include a status added during the benefit month.
        p = parameters(period.stop).gov.dhs.immigration
        status = person("immigration_status", period.this_year)
        citizen = status == status.possible_values.CITIZEN
        qualified = np.isin(status.decode_to_str(), p.qualified_noncitizen_status)
        return citizen | qualified
