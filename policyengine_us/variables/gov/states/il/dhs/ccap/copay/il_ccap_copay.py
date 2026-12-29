from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.dhs.ccap.il_ccap_countable_income import (
    il_ccap_annual_countable_income,
    yearly_amount,
)
from policyengine_us.variables.gov.states.il.dhs.ccap.il_ccap_countable_military_retirement_pay import (
    family_size as ccap_family_size,
    working_parents,
)


class il_ccap_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    label = "Illinois CCAP monthly family copayment"
    defined_for = "il_ccap_eligible"
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=54862",
        "https://www.dhs.state.il.us/OneNetLibrary/27897/documents/Forms/443455B%20CCAP%20Income%20and%20Copay%20Chart%20Eff%207.1.25.pdf#page=2",
        "https://idec.illinois.gov/content/dam/soi/en/web/idec/documents/pages/ccap-for-providers/IL444-3455B%20DEC%20-%20Important%20Parent%20Co-Payment%20Information%207.1.26.pdf#page=2",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.il.dhs.ccap
        income = (
            np.round(
                yearly_amount(
                    spm_unit,
                    period,
                    parameters,
                    "il_ccap_countable_income",
                    il_ccap_annual_countable_income,
                ),
                2,
            )
            / MONTHS_IN_YEAR
        )
        family_size = clip(
            ccap_family_size(spm_unit, period),
            p.copay.family_size.minimum,
            p.copay.family_size.maximum,
        ).astype(int)

        table_a_copay = np.zeros_like(income)
        for size in range(
            int(p.copay.family_size.minimum),
            int(p.copay.family_size.maximum) + 1,
        ):
            scale = getattr(p.copay.table_a, f"family_size_{size}")
            table_a_copay = where(
                family_size == size,
                scale.calc(income),
                table_a_copay,
            )

        # Table A's first bracket is the minimum copayment charged at or below
        # 100% of the federal poverty level, frozen at the chart's July vintage.
        # Flooring at the minimum reproduces that rule and covers zero or
        # negative income, which falls below the table's first threshold.
        ordinary_copay = max_(table_a_copay, p.copay.fpl_minimum_amount)
        # Table B halves the Table A copayment, including its one-dollar
        # minimum, reproducing the published fifty-cent lowest cell.
        table_b_applies = spm_unit("il_ccap_table_b_applies", period)
        assessed_table_copay = where(
            table_b_applies,
            ordinary_copay * p.copay.table_b.rate,
            ordinary_copay,
        )
        zero_copay = spm_unit(
            "il_ccap_non_parent_relative_child_only_tanf",
            period,
        ) | spm_unit("il_ccap_protective_care_copay_exempt", period)
        # IDHS 04.02.01 caps the family copay for parents working in child care.
        person = spm_unit.members
        worker_parent = spm_unit.any(
            working_parents(person, period)
            & person("il_ccap_works_in_child_care", period)
        )
        capped_copay = where(
            worker_parent,
            min_(assessed_table_copay, p.copay.fpl_minimum_amount),
            assessed_table_copay,
        )
        assessed_copay = where(zero_copay, 0, capped_copay)
        return where(p.in_effect, assessed_copay, 0)
