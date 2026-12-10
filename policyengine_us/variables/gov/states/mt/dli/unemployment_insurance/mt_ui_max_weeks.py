from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mt.dli.unemployment_insurance._exact import (
    cent_range,
)


class mt_ui_max_weeks(Variable):
    value_type = int
    entity = Person
    label = "Montana UI full weeks of benefit entitlement"
    unit = "week"
    definition_period = YEAR
    defined_for = StateCode.MT
    reference = (
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0220/section_0040/0390-0510-0220-0040.html",
    )

    def formula(person, period, parameters):
        # MCA 39-51-2204: the weeks come from the table line that includes
        # the ratio of total base period earnings to high quarter earnings.
        # The statute keys weeks to this ratio only, not to the state
        # unemployment rate.
        p = parameters(period).gov.states.mt.dli.unemployment_insurance.mba
        base_period_wages = person("mt_ui_base_period_wages", period)
        high_quarter_wages = person("mt_ui_high_quarter_wages", period)
        # Recover whole cents from the float32 inputs and divide in float64.
        # A float32 ratio can fall just below a line: $6,000.84 / $2,000.28 is
        # exactly 3. In float64 a ratio of whole cents lands exactly on each
        # quarter-step line it reaches and never rounds up onto one. Each wage
        # is the range of cents float32 cannot tell apart (see _exact); the
        # ratio takes the most base period wages over the least high quarter
        # wages, the claimant's favor.
        _, base_high = cent_range(base_period_wages)
        high_low, _ = cent_range(high_quarter_wages)
        base_cents = base_high.astype(np.float64)
        high_cents = high_low.astype(np.float64)
        has_high_quarter_wages = high_cents > 0
        wage_ratio = np.divide(
            base_cents,
            high_cents,
            out=np.zeros_like(base_cents),
            where=has_high_quarter_wages,
        )
        # Without high quarter wages there is no ratio and no table line.
        return where(has_high_quarter_wages, p.max_weeks.calc(wage_ratio), 0)
