from policyengine_us.model_api import *


class vt_reach_up_countable_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Vermont Reach Up countable earned income for each person"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/ESD-Procedure-P2230A.pdf#page=3",
        "https://law.justia.com/codes/vermont/title-33/chapter-11/section-1103/",
        "https://www.law.cornell.edu/regulations/vermont/13-220-Code-Vt-R-13-170-220-X",
    )
    defined_for = StateCode.VT

    def formula(person, period, parameters):
        # Per Section 2252.3: Disregard applied to each eligible household member
        p = parameters(period).gov.states.vt.dcf.reach_up.income.earned_disregard
        gross_earned = person("tanf_gross_earned_income", period)
        # P-2230A p. 3. Work in cents so half-cent disregards round up.
        wages = np.floor(gross_earned.astype(np.float64) * 100 + 0.5)
        after_flat = max_(wages - p.flat * 100, 0)
        disregard = np.floor(after_flat * p.rate + 0.5)
        return (after_flat - disregard) / 100
