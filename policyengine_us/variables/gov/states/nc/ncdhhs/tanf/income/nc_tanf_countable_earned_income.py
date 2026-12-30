from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nc.ncdhhs.tanf.income.nc_tanf_countable_gross_unearned_income import (
    monthly_income,
)


class nc_tanf_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "North Carolina TANF countable earned income"
    unit = USD
    definition_period = MONTH
    dtype = np.float64
    defined_for = StateCode.NC
    reference = (
        "https://www.ncdhhs.gov/efs-wf-06-2025a2/open#page=18",
        "https://policies.ncdhhs.gov/wp-content/uploads/wf-114_1-2-2024.pdf#page=2",
        "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2071%20-%20adult%20and%20family%20support/subchapter%20w/subchapter%20w%20rules.pdf#page=7",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nc.ncdhhs.tanf
        person = spm_unit.members
        gross_earned = monthly_income(
            person,
            period,
            p.income.earned,
            "tanf_gross_earned_income",
            ("rental_income", "farm_operations_income", "farm_rent_income"),
        )
        # State Plan Financial Rules 3: all income is counted except the
        # earnings of children and the income of SSI recipients.
        is_child = person("nc_tanf_qualifying_child", period)
        is_ssi_recipient = person("nc_tanf_ssi_recipient", period)
        # WF-114 section I counts no income of a non-parent adult caretaker or
        # of that person's spouse.
        non_parent = person("nc_tanf_excluded_non_parent_adult", period) | person(
            "nc_tanf_non_parent_caretaker", period
        )
        counted = ~is_child & ~is_ssi_recipient & ~non_parent
        countable_earned = spm_unit.sum(where(counted, gross_earned, 0))
        # State Plan Financial Rules 6: 27.5% of gross earned income is excluded.
        return countable_earned * (1 - p.income.earned_income_exclusion_rate)
