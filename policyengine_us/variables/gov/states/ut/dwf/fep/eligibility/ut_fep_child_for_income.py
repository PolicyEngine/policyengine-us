from policyengine_us.model_api import *


class ut_fep_child_for_income(Variable):
    value_type = bool
    entity = Person
    label = "Child for Utah FEP earnings exclusions"
    definition_period = MONTH
    reference = (
        "https://rules.utah.gov/wp-content/uploads/uac09_03.pdf#page=259",
        "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=200",
    )
    defined_for = StateCode.UT

    def formula_2009_03_01(person, period, parameters):
        p = parameters(period).gov.states.ut.dwf.fep.eligibility
        age = np.floor(person("age_in_month", period))
        verified = person("ut_fep_is_assistance_unit_child", period)
        # Treat SPM members below the limit as unemancipated children.
        return (age < p.child_age_limit) | ((age == p.child_age_limit) & verified)
