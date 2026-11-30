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
        "2010. The standard exclusions apply once to the combined income."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1395w-114#a_3_C",
        "https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-B/part-423/subpart-P/section-423.772",
        "https://www.ecfr.gov/current/title-20/chapter-III/part-418/subpart-D/section-418.3310",
        "https://www.ecfr.gov/current/title-20/chapter-III/part-418/subpart-D/section-418.3325",
        "https://www.ecfr.gov/current/title-20/chapter-III/part-418/subpart-D/section-418.3335",
        "https://www.ecfr.gov/current/title-20/chapter-III/part-418/subpart-D/section-418.3340#p-418.3340(f)",
        "https://www.ecfr.gov/current/title-20/chapter-III/part-418/subpart-D/section-418.3350",
        "https://secure.ssa.gov/poms.nsf/lnx/0603020050",
        "https://secure.ssa.gov/poms.nsf/lnx/0500830505",
    )

    def formula_2006(person, period, parameters):
        p = parameters(period)
        excluded = p.gov.hhs.medicare.part_d.low_income_subsidy.income.excluded_sources
        # SSI's unearned income sources without the ones the subsidy excludes,
        # so a change to SSI's list carries through and an excluded source is
        # never subtracted when SSI no longer counts it.
        sources = [
            source
            for source in p.gov.ssa.ssi.income.sources.unearned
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

        earned = person("ssi_earned_income", period)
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
