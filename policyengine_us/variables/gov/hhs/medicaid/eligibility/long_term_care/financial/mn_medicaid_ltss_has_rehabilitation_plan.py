from policyengine_us.model_api import *


class mn_medicaid_ltss_has_rehabilitation_plan(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Minnesota Medical Assistance LTSS individual plan of rehabilitation flag"
    documentation = (
        "Whether the disabled institutionalized Medical Assistance resident is "
        "employed under an individual plan of rehabilitation qualifying for "
        "the special personal work allowance ($80 plus work-related expenses) "
        "under Minn. Stat. § 256B.36. Non-carryover monthly boolean input."
    )
    reference = ("https://www.revisor.mn.gov/statutes/cite/256B.36",)

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=bool)
