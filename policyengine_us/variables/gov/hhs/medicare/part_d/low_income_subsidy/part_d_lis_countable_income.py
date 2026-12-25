from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)

from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


class part_d_lis_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Medicare Part D low-income subsidy countable income"
    documentation = (
        "Countable income in the determination period for the person and a "
        "spouse living with them. Annual inputs are used for full-year "
        "determinations. For a first application, amounts received before "
        "the application month can be supplied separately. Interest and "
        "dividends are excluded, and in-kind support counts only before "
        "2010. Gambling winnings count without an offset for gambling losses. "
        "One spouse's business loss does not reduce the other's earnings. "
        "The standard exclusions apply once to the combined income."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap7-subchapXVIII-partD-subpart2-sec1395w-114.pdf#page=3",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/pdf/CFR-2025-title42-vol3-part423-subpartP.pdf#page=2",
        # PDF pages 7-10
        "https://www.govinfo.gov/content/pkg/CFR-2025-title20-vol2/pdf/CFR-2025-title20-vol2-part418-subpartD.pdf#page=7",
        "https://secure.ssa.gov/poms.nsf/lnx/0603020025",
        "https://secure.ssa.gov/poms.nsf/lnx/0603020050",
        "https://secure.ssa.gov/poms.nsf/lnx/0500830505",
        "https://secure.ssa.gov/poms.nsf/lnx/0500830525#b1",
    )

    def formula_2006(person, period, parameters):
        p = parameters(period)
        excluded = p.gov.hhs.medicare.part_d.low_income_subsidy.income.excluded_sources
        # Count SSI's modeled sources and gross gambling winnings, subject to
        # the LIS exclusions. A future addition to SSI's list counts once.
        # 20 CFR 418.3335(a) and POMS SI 00830.525 B.1.
        ssi_sources = p.gov.ssa.ssi.income.sources.unearned
        sources = [
            source
            for source in dict.fromkeys((*ssi_sources, "gambling_winnings"))
            if source not in excluded
        ]
        # SSI counts net rental income, and expenses above the rent do not
        # offset other income (POMS SI 00830.505), so no source counts below
        # zero, for either spouse.
        unearned = person.filled_array(0.0)
        exclusions = {
            "retirement_distributions": "part_d_lis_retirement_resource_conversion",
            "social_security": "part_d_lis_social_security_cola_exclusion",
        }
        for source in sources:
            amount = person(source, period)
            if source in exclusions:
                amount = amount - max_(person(exclusions[source], period), 0)
            unearned = unearned + max_(amount, 0)
        if period.start.year < 2010:
            unearned = unearned + max_(person("part_d_lis_in_kind_support", period), 0)

        earned = max_(person("ssi_earned_income", period), 0)
        impairment = max_(
            person("part_d_lis_impairment_work_expense_exclusion", period), 0
        )
        blind = max_(person("part_d_lis_blind_work_expense_exclusion", period), 0)
        spouse = _ssi_spouse_index(person, period)
        spouse_row = max_(spouse, 0)

        def couple_total(amount):
            return amount + where(spouse >= 0, amount[spouse_row], 0)

        months = 13 - np.clip(person("part_d_lis_application_month", period), 1, 12)
        before_earned = max_(
            person("part_d_lis_pre_application_earned_income", period), 0
        )
        before_unearned = max_(
            person("part_d_lis_pre_application_unearned_income", period), 0
        )
        included_earned = max_(
            couple_total(earned) - where(months < 12, before_earned, 0), 0
        )
        included_unearned = max_(
            couple_total(unearned) - where(months < 12, before_unearned, 0), 0
        )
        return months * _apply_ssi_exclusions_monthly(
            included_earned / months,
            included_unearned / months,
            parameters,
            period,
            impairment_work_expense=couple_total(impairment) / months,
            blind_work_expense=couple_total(blind) / months,
        )
