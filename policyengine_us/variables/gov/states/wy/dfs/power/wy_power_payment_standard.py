from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wy.dfs.power.eligibility.wy_power_unit_member import (
    _budget_grandparent,
    _minor_parent_at_home,
    _receives_ssi,
    _separate_relatives,
)


class wy_power_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Wyoming POWER payment standard"
    unit = USD
    definition_period = MONTH
    reference = (
        # W.S. 42-2-106(b) and DFS Manual Section 905(B)(1)(b)–(c).
        "https://wyoleg.gov/statutes/compress/title42.pdf#page=16",
        "https://dfs.wyo.gov/accordions/snap-and-power-policy-manual-900-extended-menu/",
        "https://dfs.wyo.gov/about/policy-manuals/snap-and-power-policy-manual/table-ii-power-income-limits/",
        "https://dfs.wyo.gov/about/policy-manuals/snap-and-power-policy-manual/",
    )
    defined_for = StateCode.WY

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.wy.dfs.power.payment_standard
        unit_size = spm_unit("spm_unit_size", period.this_year)
        member = spm_unit.members("wy_power_unit_member", period)
        excluded = spm_unit.sum(~member)
        unit_size = unit_size - excluded
        capped_size = clip(unit_size, 1, p.max_unit_size).astype(int)
        # Section 905(B)(1)(b), code R, puts units in government-subsidized
        # housing on the shelter-disqualified schedule even if they pay rent.
        in_subsidized_housing = spm_unit(
            "receives_housing_assistance", period.this_year
        )
        qualified = spm_unit("wy_power_shelter_qualified", period)
        # A change within this unit identifies a monthly shelter schedule.
        mixed = np.any(
            [
                spm_unit("wy_power_shelter_qualified", month) != qualified
                for month in period.this_year.get_subperiods(MONTH)
            ],
            axis=0,
        )
        # Code S applies when the unit excludes an SSI recipient.
        ssi = _receives_ssi(spm_unit.members, period)
        if np.any(ssi):
            grandparents, _ = _separate_relatives(spm_unit.members, period, parameters)
            ssi = ssi & ~grandparents
        has_ssi = spm_unit.any(ssi)
        shelter_qualified = qualified & (mixed | ~in_subsidized_housing) & ~has_ssi
        # Code M follows residence even when §1101(B) budgets the
        # grandparent separately and the young parent pays rent.
        residents = member | _budget_grandparent(spm_unit.members, period, parameters)
        shelter_qualified = shelter_qualified & ~spm_unit.any(
            _minor_parent_at_home(spm_unit.members, period, parameters, residents)
        )
        # Per Table II: Sizes 7-12 have same payment standard
        standard = where(
            shelter_qualified,
            p.shelter_qualified[capped_size],
            p.shelter_disqualified[capped_size],
        )
        return where(unit_size > 0, standard, 0)
