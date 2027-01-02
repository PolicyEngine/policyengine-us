from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.reach_up.eligibility.vt_reach_up_dependent_child import (
    dependent_child_status,
)
from policyengine_us.variables.gov.states.vt.dcf.reach_up.eligibility.vt_reach_up_full_time_secondary_student import (
    secondary_attendance,
)
from policyengine_us.variables.gov.states.vt.dcf.reach_up.income.vt_reach_up_student import (
    resolved,
    annual_enrollment,
)


class vt_reach_up_countable_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Vermont Reach Up countable earned income for each person"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/ESD-Procedure-P2230A.pdf#page=3",
        # Rule 2276(O), carried forward in Rule 2253(a)(16).
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules-Adopted/B11-04F.pdf#page=30",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/B23-04.pdf#page=90",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2200-Reach-Up.pdf#page=78",
        "https://legislature.vermont.gov/statutes/section/33/011/01103",
    )
    defined_for = StateCode.VT

    def formula(person, period, parameters):
        # Per Section 2252.3: Disregard applied to each eligible household member
        p = parameters(period).gov.states.vt.dcf.reach_up.income.earned_disregard
        gross_earned = person("tanf_gross_earned_income", period)
        # Entered full-time attendance makes a student, whatever the student input says.
        student = resolved(
            person, period, "vt_reach_up_student", annual_enrollment
        ) | resolved(
            person,
            period,
            "vt_reach_up_full_time_secondary_student",
            secondary_attendance,
        )
        dependent_child = resolved(
            person,
            period,
            "vt_reach_up_dependent_child",
            lambda people, month: dependent_child_status(people, month, parameters),
        )
        gross_earned = where(dependent_child & student, 0, gross_earned)
        # P-2230A p. 3. Work in cents so half-cent disregards round up.
        wages = np.floor(gross_earned.astype(np.float64) * 100 + 0.5)
        after_flat = max_(wages - p.flat * 100, 0)
        disregard = np.floor(after_flat * p.rate + 0.5)
        return (after_flat - disregard) / 100
